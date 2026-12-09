import time
from dotenv import load_dotenv
from langfuse import get_client

load_dotenv()
langfuse = get_client()


def consultar_datos_demo(consulta: str):
    with langfuse.start_as_current_observation(
        as_type="tool",
        name="supabase.query_demo",
        input={"tipo_consulta": "demo"},
    ) as tool_span:
        inicio = time.perf_counter()

        try:
            # Simulación temporal de una operación externa.
            time.sleep(0.4)

            resultado = {
                "filas": 3,
                "estado": "ok",
            }

            duracion_ms = round(
                (time.perf_counter() - inicio) * 1000,
                2,
            )

            tool_span.update(
                output={"filas": resultado["filas"], "estado": "ok"},
                metadata={
                    "duration_ms": duracion_ms,
                    "environment": "development",
                },
            )

            return resultado

        except Exception as exc:
            tool_span.update(
                level="ERROR",
                status_message=type(exc).__name__,
            )
            raise


def ejecutar_tarea():
    with langfuse.start_as_current_observation(
        as_type="span",
        name="agente-consulta-supabase",
        input={"objetivo": "Consultar registros de prueba"},
    ) as root:
        resultado = consultar_datos_demo("consulta de prueba")
        root.update(output=resultado)


if __name__ == "__main__":
    ejecutar_tarea()
    langfuse.flush()
