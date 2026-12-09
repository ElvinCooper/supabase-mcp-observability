# Supabase MCP Observability

**Laboratorio de observabilidad basado en Python para monitorear llamadas a herramientas MCP de Supabase mediante Langfuse Cloud.**

Este proyecto explora cómo instrumentar un servidor remoto de Supabase Model Context Protocol (MCP) utilizando Python y Langfuse Cloud, permitiendo registrar trazas de ejecución, llamadas a herramientas, estados de respuesta y tiempos de latencia.

El objetivo es construir una capa reutilizable de observabilidad para integraciones MCP, evitando exponer información sensible durante el proceso de instrumentación.

## Descripción general

El proyecto establece una conexión con Supabase mediante su servidor MCP remoto, utilizando autenticación OAuth y transporte Streamable HTTP.

Python funciona como cliente MCP y capa de instrumentación, mientras que Langfuse Cloud recopila y visualiza las trazas de ejecución.

### Arquitectura

```text
Cliente MCP en Python
        |
        v
Servidor MCP de Supabase
        |
        v
Ejecución de herramientas MCP
        |
        v
Instrumentación con Langfuse
        |
        v
Langfuse Cloud
        |
        v
Trazas y observabilidad
```

## Tecnologías utilizadas

- **Python 3.13:** lenguaje principal del proyecto.
- **Model Context Protocol (MCP):** protocolo de comunicación con herramientas externas.
- **Supabase MCP Server:** acceso a herramientas y funcionalidades de Supabase.
- **Langfuse Cloud:** plataforma de observabilidad y seguimiento de ejecuciones.
- **OAuth 2.0:** autenticación con el servidor MCP remoto.
- **HTTPX:** comunicación HTTP.
- **python-dotenv:** gestión de variables de entorno.

## Funcionalidades implementadas

- Autenticación OAuth con el servidor MCP remoto de Supabase.
- Comunicación mediante transporte Streamable HTTP.
- Descubrimiento automático de herramientas MCP disponibles.
- Instrumentación reutilizable mediante `call_observed_tool()`.
- Generación de trazas jerárquicas con observaciones de Langfuse.
- Medición del tiempo de ejecución de cada herramienta.
- Registro del estado de ejecución y metadatos de respuesta.
- Lista de herramientas permitidas (*allowlist*) para restringir las operaciones ejecutables.
- Exclusión de información sensible de los registros de telemetría.

## Herramientas MCP

Actualmente se han ejecutado y validado satisfactoriamente las siguientes herramientas de solo lectura:

| Herramienta | Descripción | Estado |
|---|---|---|
| `list_tables` | Consulta las tablas de la base de datos. | Validada |
| `list_extensions` | Consulta las extensiones de PostgreSQL. | Validada |
| `list_migrations` | Consulta las migraciones de la base de datos. | Validada |

Herramientas disponibles para las siguientes etapas:

- `search_docs`
- `query_logs`
- `get_issues`
- `get_advisors`

**Nota de seguridad:** `execute_sql` se encuentra excluida intencionalmente de la lista local de herramientas permitidas.

## Observabilidad con Langfuse

Cada ejecución genera una observación principal denominada:

`supabase-mcp-session`

Las llamadas individuales a las herramientas MCP se registran como observaciones hijas.

Ejemplo de una traza:

```text
supabase-mcp-session
├── supabase.list_tables
├── supabase.list_extensions
└── supabase.list_migrations
```

Cada observación registra:

- Nombre de la herramienta.
- Nombres de los argumentos utilizados.
- Tiempo de ejecución.
- Estado de la operación.
- Cantidad de bloques de respuesta.

La implementación evita registrar credenciales, valores completos de los argumentos o respuestas completas de la base de datos.

## Estructura del proyecto

```text
supabase-mcp-observability/
│
├── .env                  # Variables de entorno locales
├── .gitignore
├── app.py                # Demostración de instrumentación Langfuse
├── mcp_client.py         # Cliente MCP de Supabase
├── requirements.txt
├── requirements-lock.txt
└── README.md
```

## Instalación y configuración

### 1. Clonar el repositorio

```bash
git clone https://github.com/ElvinCooper/supabase-mcp-observability.git

cd supabase-mcp-observability
```

### 2. Crear el entorno virtual

```bash
python -m venv .venv

source .venv/bin/activate
```

### 3. Instalar las dependencias

```bash
python -m pip install -r requirements.txt
```

### 4. Configurar las variables de entorno

Crear un archivo `.env` local con las credenciales y configuraciones necesarias:

- Credenciales de Langfuse Cloud.
- Endpoint del servidor MCP remoto de Supabase.
- Configuraciones adicionales requeridas por el cliente.

**Importante:** nunca subir el archivo `.env` ni los tokens OAuth al repositorio.

### 5. Configurar la autenticación OAuth

El cliente utiliza OAuth para autenticarse con el servidor MCP remoto de Supabase.

Cuando el cliente Python se ejecuta en un VPS remoto, se puede establecer un túnel SSH desde la máquina local:

```bash
ssh -L 3030:127.0.0.1:3030 usuario@servidor
```

Mantener el túnel activo durante la ejecución cuando el callback de OAuth necesite acceder al equipo local.

### 6. Ejecutar el cliente MCP

```bash
python mcp_client.py
```

El cliente inicializa la sesión MCP, descubre las herramientas disponibles, ejecuta las pruebas configuradas de solo lectura y envía las observaciones a Langfuse Cloud.

## Consideraciones de seguridad

- Las credenciales se gestionan mediante variables de entorno.
- Los tokens OAuth se almacenan localmente y no deben versionarse.
- El archivo `.env` está excluido del control de versiones.
- Las herramientas MCP se restringen mediante una lista explícita de permisos.
- `execute_sql` está excluida del flujo de ejecución actual.
- La telemetría evita almacenar argumentos sensibles y contenidos completos de las respuestas.

Este repositorio es un laboratorio experimental de aprendizaje y no constituye una implementación de seguridad lista para producción.

## Hoja de ruta

- [x] Configurar autenticación OAuth con Supabase MCP.
- [x] Establecer conexión mediante Streamable HTTP.
- [x] Integrar Langfuse Cloud.
- [x] Implementar instrumentación reutilizable para herramientas MCP.
- [x] Validar múltiples llamadas MCP de solo lectura.
- [ ] Ampliar la instrumentación a las herramientas restantes.
- [ ] Mejorar el seguimiento de errores y los metadatos de observabilidad.
- [ ] Implementar evaluaciones estructuradas y métricas de observabilidad.
- [ ] Explorar plataformas adicionales como OpenLIT y Opik.

## Objetivo del proyecto

Este proyecto forma parte de una exploración práctica sobre infraestructura de agentes de IA, integraciones MCP y observabilidad de aplicaciones basadas en modelos de lenguaje.

Se centra en comprender cómo monitorear la ejecución de herramientas, medir latencias, rastrear operaciones y construir sistemas basados en IA que sean más observables y fáciles de diagnosticar.

---

**Autor:** [Elvin Cooper](https://github.com/ElvinCooper)

**Portafolio:** [elvindev.dev](https://www.elvindev.dev/)

**Estado:** En desarrollo