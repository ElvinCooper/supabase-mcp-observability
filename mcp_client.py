import asyncio
import json
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

import httpx
from dotenv import load_dotenv
import time
from langfuse import get_client

from mcp.client.auth import OAuthClientProvider, TokenStorage
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import (
    OAuthClientMetadata,
    OAuthClientInformationFull,
    OAuthToken,
)

load_dotenv()
langfuse = get_client()

READ_ONLY_TOOLS = {
    "search_docs",
    "list_tables",
    "list_extensions",
    "list_migrations",
    "query_logs",
    "get_issues",
    "get_advisors",
}


async def call_observed_tool(session, name, arguments):
    if name not in READ_ONLY_TOOLS:
        raise PermissionError(f"Herramienta no permitida: {name}")

    # No enviamos valores de entrada potencialmente sensibles a Langfuse.
    safe_input = {
        "argument_names": sorted(arguments.keys()),
    }

    with langfuse.start_as_current_observation(
        as_type="tool",
        name=f"supabase.{name}",
        input=safe_input,
    ) as observation:

        start = time.perf_counter()

        try:
            result = await session.call_tool(name, arguments=arguments)

            duration_ms = round(
                (time.perf_counter() - start) * 1000, 2
            )

            is_error = bool(getattr(result, "isError", False))

            summary = {
                "estado": "error" if is_error else "ok",
                "bloques_respuesta": len(result.content),
            }

            observation.update(
                output=summary,
                level="ERROR" if is_error else "DEFAULT",
                status_message="Error devuelto por MCP" if is_error else None,
                metadata={
                    "duration_ms": duration_ms,
                    "tool": name,
                },
            )

            if is_error:
                raise RuntimeError(f"La herramienta {name} devolvió un error")

            print(f"{name}: {summary} ({duration_ms} ms)")
            return result

        except Exception as exc:
            observation.update(
                level="ERROR",
                status_message=type(exc).__name__,
            )
            raise

SERVER_URL = os.getenv("SUPABASE_MCP_URL")
REDIRECT_URI = "http://localhost:3030/callback"
TOKEN_PATH = Path.home() / ".config/supabase-mcp-observability/oauth.json"


class FileTokenStorage(TokenStorage):

    def __init__(self, path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.path.parent, 0o700)

    def read(self):
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text())

    def write(self, data):
        fd, temp_path = tempfile.mkstemp(dir=self.path.parent)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w") as file:
                json.dump(data, file)
            os.replace(temp_path, self.path)
            os.chmod(self.path, 0o600)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    async def get_tokens(self):
        data = self.read().get("tokens")
        return OAuthToken.model_validate(data) if data else None

    async def set_tokens(self, tokens):
        data = self.read()
        data["tokens"] = tokens.model_dump(mode="json")
        self.write(data)

    async def get_client_info(self):
        data = self.read().get("client_info")
        return OAuthClientInformationFull.model_validate(data) if data else None

    async def set_client_info(self, client_info):
        data = self.read()
        info = client_info.model_dump(mode="json")

        if info.get("client_secret"):
            info["token_endpoint_auth_method"] = "client_secret_post"

        data["client_info"] = info
        self.write(data)


async def main():
    if not SERVER_URL:
        raise RuntimeError("Falta SUPABASE_MCP_URL en .env")

    loop = asyncio.get_running_loop()
    callback_future = loop.create_future()

    async def redirect_handler(url):
        print("\n=== AUTORIZACIÓN SUPABASE ===")
        print("Abre esta URL en el navegador de Windows:\n")
        print(url)
        print("\nEsperando autorización OAuth...")

    async def callback_handler():
        return await asyncio.wait_for(callback_future, timeout=300)

    async def handle_callback(reader, writer):
        try:
            request = await reader.readline()
            parts = request.decode().split()

            if len(parts) < 2:
                return

            method, target = parts[0], parts[1]

            while await reader.readline() not in (b"\r\n", b"\n", b""):
                pass

            parsed = urlsplit(target)

            if method != "GET" or parsed.path != "/callback":
                body = b"Ruta no valida"
                status = b"404 Not Found"
            else:
                params = parse_qs(parsed.query)
                code = params.get("code", [None])[0]
                state = params.get("state", [None])[0]
                error = params.get("error", [None])[0]

                if error and not callback_future.done():
                    callback_future.set_exception(
                        RuntimeError(f"OAuth rechazado: {error}")
                    )
                elif code and not callback_future.done():
                    callback_future.set_result((code, state))

                body = b"Autorizacion recibida. Puedes cerrar esta ventana."
                status = b"200 OK"

            writer.write(
                b"HTTP/1.1 " + status +
                b"\r\nContent-Type: text/plain; charset=utf-8" +
                b"\r\nContent-Length: " + str(len(body)).encode() +
                b"\r\nConnection: close\r\n\r\n" + body
            )
            await writer.drain()

        except Exception as exc:
            print("Error en callback:", str(exc))
        finally:
            writer.close()
            await writer.wait_closed()

    metadata = OAuthClientMetadata(
        redirect_uris=[REDIRECT_URI],
        token_endpoint_auth_method="none",
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        client_name="Supabase MCP Observability Lab",
    )

    oauth = OAuthClientProvider(
        server_url=SERVER_URL,
        client_metadata=metadata,
        storage=FileTokenStorage(TOKEN_PATH),
        redirect_handler=redirect_handler,
        callback_handler=callback_handler,
        timeout=300,
    )

    print("Iniciando cliente MCP...")
    print("Callback local:", REDIRECT_URI)

    server = await asyncio.start_server(
        handle_callback,
        host="127.0.0.1",
        port=3030,
    )

    try:
        async with server:
            async with httpx.AsyncClient(
                auth=oauth,
                timeout=httpx.Timeout(30, read=300),
            ) as http_client:

                async with streamable_http_client(
                    SERVER_URL,
                    http_client=http_client,
                ) as (read_stream, write_stream, _):

                    async with ClientSession(
                        read_stream,
                        write_stream,
                    ) as session:

                        await session.initialize()
                        print("\nConexión MCP establecida.")

                        result = await session.list_tools()
                        print(f"\nHerramientas encontradas: {len(result.tools)}")

                        for tool in result.tools:
                            info = tool.model_dump(mode="json")
                            print(f"\nHerramienta: {info.get('name')}")
                            print(json.dumps(
                                info.get("inputSchema", {}),
                                indent=2,
                                ensure_ascii=False,
                            ))

                        # Traza principal en Langfuse
                        with langfuse.start_as_current_observation(
                            as_type="span",
                            name="supabase-mcp-session",
                            input={
                                "objetivo": "Probar herramientas MCP de solo lectura"
                            },
                        ) as root:

                            pruebas = [
                                (
                                    "list_tables",
                                    {"schemas": ["public"], "verbose": False},
                                ),
                                ("list_extensions", {}),
                                ("list_migrations", {}),
                            ]

                            resultados = {}

                            for nombre, argumentos in pruebas:
                                try:
                                    resultado = await call_observed_tool(
                                        session,
                                        nombre,
                                        argumentos,
                                    )

                                    resultados[nombre] = {
                                        "estado": "ok",
                                        "bloques_respuesta": len(
                                            resultado.content
                                        ),
                                    }

                                except Exception as exc:
                                    resultados[nombre] = {
                                        "estado": "error",
                                        "error": type(exc).__name__,
                                    }

                            root.update(output=resultados)

                            print("\nResumen de pruebas:")
                            print(
                                json.dumps(
                                    resultados,
                                    indent=2,
                                    ensure_ascii=False,
                                )
                            )

                        langfuse.flush()

    finally:
        server.close()
        await server.wait_closed()


if __name__ == "__main__":
    asyncio.run(main())
