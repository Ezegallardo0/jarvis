<div align="center">

<img src="docs/images/jarvis-banner.png" alt="J.A.R.V.I.S. Banner" width="100%" />

<br />

<img src="jarvis.ico" alt="Logo de JARVIS" width="96" />

# J.A.R.V.I.S.
### *Just A Rather Very Intelligent System — Asistente Personal Inteligente para Windows*

**Voz local en español · HUD futurista · Cerebro Multi-IA · Memoria persistente · Automatización de PC**

<p>
  <a href="https://github.com/Ezegallardo0/jarvis">
    <img src="https://img.shields.io/badge/Proyecto-J.A.R.V.I.S.-0A192F?style=for-the-badge&logo=github&logoColor=54C9F1" alt="JARVIS">
  </a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/IA-Local%20%2B%20Cloud-7C3AED?style=for-the-badge&logo=openai&logoColor=white" alt="IA Local y Cloud">
  <img src="https://img.shields.io/badge/Memoria-SQLite-0F766E?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/Voz-Sherpa--ONNX%20%2B%20Piper-0284C7?style=for-the-badge" alt="Voz Neural">
</p>

<p>
  <a href="#-qué-es-jarvis">Acerca de</a> •
  <a href="#-interfaz-hud">Interfaz HUD</a> •
  <a href="#-funcionalidades-principales">Funcionalidades</a> •
  <a href="#-instalación-paso-a-paso">Instalación</a> •
  <a href="#-arquitectura-y-módulos">Arquitectura</a> •
  <a href="#-integraciones-y-credenciales">Integraciones</a> •
  <a href="#-pruebas-y-compilación">Tests y Build</a>
</p>

</div>

---

## 🧠 ¿Qué es JARVIS?

**J.A.R.V.I.S.** es un asistente personal de escritorio para **Windows** construido en Python con una arquitectura modular, **local-first** y extensible. Combina reconocimiento de voz en tiempo real, síntesis de voz neuronal, modelos de IA locales y en la nube, memoria de largo plazo, conversaciones persistentes, habilidades independientes y control seguro del sistema operativo.

> [!TIP]
> Podés hablarle por micrófono o escribirle en el chat: **JARVIS responde siempre con su voz configurada** y mantiene la conversación sincronizada en su interfaz HUD futurista.

---

## 🖥️ Interfaz HUD

<div align="center">
  <img src="docs/images/jarvis-hud-preview.png" alt="Vista previa del HUD de JARVIS" width="92%" />
  <br />
  <sub><i>Centro de control futurista servido localmente con navegación por secciones, telemetría en vivo y Arc Reactor reactivo al audio.</i></sub>
</div>

<br />

La interfaz (`hud/index.html` + `ui.py`) está organizada en **8 secciones principales** desde la barra lateral:

| Sección | Qué podés hacer ahí |
| :--- | :--- |
| 🏠 **Inicio** | Dashboard ejecutivo con estado de micrófono, voz TTS, modelo IA activo, resumen de memoria, telemetría CPU/RAM/Disco, Spotify, Visión computacional y accesos rápidos. |
| 💬 **Chat** | Estudio de conversación en dos columnas con **Chats recientes** (buscar, crear, abrir/retomar, renombrar, eliminar con confirmación) y adjuntos de texto/PDF/imágenes/Office. |
| 🧬 **Memoria** | Administración de recuerdos persistentes por categoría (`perfil`, `preferencias`, `decisiones`, `conversaciones`, `contexto_temporal`) con edición y bloqueo de secretos. |
| 📁 **Proyectos** | Panel dedicado para proyectos y tareas que JARVIS recuerda (tecnologías, estado, objetivos y tareas vinculadas). |
| ⚡ **Automatizaciones** | Control del servicio persistente de Windows (`automation_service.py`), recordatorios/alertas programadas y activación de **Habilidades** (`skills/`). |
| 🔗 **Integraciones** | Conexión oficial con **Google Workspace** (OAuth 2.0), GitHub, Spotify, Clima (Open-Meteo) y Cloudflare. |
| 🤖 **Modelos de IA** | Selección de proveedor principal, respaldo/Ensemble, gestión segura de API keys y descarga de modelos locales con verificación SHA-256. |
| ⚙️ **Configuración** | Ajustes de nombre del usuario, dispositivos de audio, voz TTS, temas visuales (`Cian`, `Violeta`, `Verde`), permisos de control y diagnóstico/tests. |

---

## ✨ Funcionalidades Principales

<table>
<tr>
<td width="50%" valign="top">

### 🎙️ Voz y Audio Local
- **Reconocimiento local (STT):** [sherpa_stt.py](sherpa_stt.py) con modelo streaming en español (`Zipformer`) en CPU.
- **Palabra de activación:** [wake_word.py](wake_word.py) (opcional, descarga verificada).
- **Voz de salida (TTS):** [voice.py](voice.py) compatible con **Cartesia**, **Piper** (local), **ElevenLabs** y **Voz de Windows** con fallback automático.
- **Audio inteligente:** detección de actividad vocal (VAD), interrupción natural al hablar, cancelación de eco acústico ([audio_aec.py](audio_aec.py)) y modo **JARVIS LIVE** ([live_voice.py](live_voice.py)).

</td>
<td width="50%" valign="top">

### 🧠 Cerebro Multi-IA y Memoria
- **Local + Cloud:** [brain.py](brain.py) y [ai_providers.py](ai_providers.py) integran **Ollama**, **Gemini**, **OpenAI**, **Groq**, **Cloudflare Workers AI**, **OpenRouter** y **Cursor**.
- **Modo Ensemble y Fallback:** estrategias `rapido`, `mejor`, `verificar` y `votar`, más enfriamiento y recuperación automática ante errores.
- **Memoria de largo plazo ([memory_system.py](memory_system.py)):** SQLite categorizado con detección de duplicados, contradicciones y bloqueo automático de claves/contraseñas.
- **Chats recientes ([chat_system.py](chat_system.py)):** historial persistente con resúmenes automáticos y contexto cruzado entre chats.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🧩 Habilidades, Agentes y Herramientas
- **Motor determinista local ([core_engine.py](core_engine.py)):** ejecuta órdenes directas sin gastar tokens ni latencia de IA.
- **Habilidades modulares ([skills_manager.py](skills_manager.py)):** módulos independientes en `skills/` (`github`, `spotify`, `weather`, `file_manager`, `custom_skills`) con permisos verificados y logs por módulo.
- **Sistema de agentes ([agent_system.py](agent_system.py)):** delegación estructurada de subtareas.
- **Control de PC y Visión ([tools.py](tools.py), [visionTools.py](visionTools.py)):** gestión segura de archivos, apps permitidas, ventanas, Word, Paint y análisis visual local con Ollama.

</td>
<td width="50%" valign="top">

### ⚡ Automatizaciones e Integraciones
- **Servicio persistente de Windows ([automation_service.py](automation_service.py)):** ejecuta recordatorios, alertas y tareas recurrentes aunque cierres el HUD, usando SQLite + Windows Named Pipe autenticado (sin puertos TCP abiertos).
- **Google Workspace ([google_integration.py](google_integration.py)):** OAuth 2.0 PKCE con tokens en Windows Credential Manager para **Calendar**, **Gmail** y **Google Drive**.
- **Otros servicios:** búsqueda web (`ddgs`), repos/issues de GitHub, control de Spotify ([spotyfyTools.py](spotyfyTools.py)) y pronóstico con Open-Meteo.

</td>
</tr>
</table>

---

## 🏗️ Arquitectura y Módulos

```mermaid
flowchart TB
    HUD["🖥️ HUD Web Local (ui.py + hud/index.html)<br/>HTTP/SSE + Token de Sesión"]
    Launcher["🚀 Orquestador (launcher.py / main.py)<br/>Ciclo de vida, Voz y Eventos"]
    Brain["🧠 Cerebro Multi-IA (brain.py)<br/>Ollama · Gemini · OpenAI · Groq · Cloudflare"]
    Core["⚙️ Core Engine (core_engine.py + tools.py)<br/>Comandos locales, validaciones y confirmaciones"]
    Voice["🎙️ Pipeline de Audio (voice.py · sherpa_stt.py · live_voice.py)<br/>Sherpa-ONNX · Piper · Cartesia · AEC"]
    Mem["🧬 Memoria & Chats (memory_system.py · chat_system.py)<br/>SQLite WAL · Proyectos · Resúmenes"]
    Skills["🧩 Skills & Agentes (skills_manager.py · agent_system.py)<br/>Manifiestos · Permisos · Logs"]
    Ext["🔌 Integraciones & Servicio (google_integration.py · automation_service.py)<br/>OAuth 2.0 PKCE · Named Pipe IPC"]

    HUD <--> Launcher
    Launcher <--> Voice
    Launcher <--> Brain
    Brain <--> Core
    Brain <--> Mem
    Core <--> Skills
    Core <--> Ext
```

<details>
<summary><b>📂 Estructura de carpetas del repositorio (clic para expandir)</b></summary>

```text
jarvis/
├── main.py / launcher.py          # Puntos de entrada (CLI voz y aplicación HUD completa)
├── brain.py                       # Razonamiento conversacional, Ensemble y resúmenes
├── core_engine.py                 # Reconocimiento determinista de comandos y trazabilidad
├── tools.py                       # Catálogo de herramientas, permisos y confirmaciones
├── memory_system.py               # Memoria estructurada persistente (SQLite)
├── chat_system.py                 # Chats recientes persistentes y resúmenes (SQLite)
├── skills_manager.py              # Gestor seguro de habilidades modulares
├── agent_system.py                # Coordinación de agentes especializados
├── google_integration.py          # OAuth 2.0 PKCE para Calendar, Gmail y Drive
├── automation_service.py          # Servicio Windows independiente + Named Pipe IPC
├── model_manager.py               # Descarga bajo demanda y verificación SHA-256
├── ollama_manager.py              # Administración de servicio y modelos Ollama
├── voice.py / live_voice.py       # Síntesis TTS, VAD, interrupciones y modo LIVE
├── sherpa_stt.py / wake_word.py   # Reconocimiento de voz y wake word local
├── audio_aec.py / voice_state.py  # Cancelación de eco acústico y estado de audio
├── file_intelligence.py           # Lectura segura de adjuntos (PDF, DOCX, XLSX, código)
├── ai_providers.py / ai_provider_*# Adaptadores, fallback, errores y configuración IA
├── ui.py / hud/index.html         # Servidor HTTP/SSE autenticado e interfaz HUD
├── skills/                        # Habilidades incluidas (github, spotify, weather, file_manager)
├── tests/                         # Suite automatizada de pruebas unitarias e integración
├── docs/                          # Arquitectura, guía de proveedores gratuitos e imágenes
├── run.bat / run.vbs              # Lanzadores rápidos en Windows
├── build_exe.bat / Jarvis.spec    # Empaquetado portable con PyInstaller
└── requirements.txt               # Dependencias Python del proyecto
```

</details>

---

## 🛠️ Instalación Paso a Paso

### Requisitos previos
- **Sistema operativo:** Windows 10 o Windows 11 (64 bits).
- **Python:** versión **3.10 o superior**.
- **Git:** para clonar el repositorio.
- **Navegador compatible para el HUD:** Microsoft Edge o Google Chrome instalado.
- **Ollama** *(opcional pero recomendado para IA local y visión)*: [ollama.com](https://ollama.com/).

### 1. Clonar el repositorio

```powershell
git clone https://github.com/Ezegallardo0/jarvis.git
cd jarvis
```

### 2. Crear y activar el entorno virtual

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Instalar dependencias

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Descargar el modelo local de voz (Sherpa-ONNX)

Descarga y verifica por checksum el modelo streaming en español (~156 MB):

```powershell
python download_sherpa_model.py
```

*(Opcional)* Si querés usar detección de palabra de activación (*wake word*):

```powershell
python download_wake_word_model.py
```

### 5. Configurar Ollama *(para IA local y análisis visual)*

Instalá Ollama y descargá un modelo conversacional (y opcionalmente el modelo visual):

```powershell
ollama pull qwen2.5:3b
ollama pull qwen2.5vl:3b
```

### 6. Iniciar JARVIS

Podés iniciarlo con interfaz HUD completa (recomendado):

```powershell
.\venv\Scripts\python.exe launcher.py
```

O usando los lanzadores directos de Windows:
- **`run.vbs`** (inicia sin ventana de consola).
- **`run.bat`** (verifica dependencias e inicia `launcher.py`).
- **`python main.py`** (modo consola por voz).

> [!NOTE]
> En el primer inicio, JARVIS te preguntará tu nombre para personalizar los saludos según el horario local y solicitará autorización para controlar funciones del ordenador (podés cambiarlo cuando quieras en **Configuración**).

---

## 🔌 Integraciones y Credenciales

Todas las API keys y tokens OAuth se almacenan localmente en el **Administrador de credenciales de Windows (`keyring`)** y nunca se guardan en texto plano dentro del código.

| Servicio | Cómo configurarlo | Notas |
| :--- | :--- | :--- |
| **Proveedores de IA** | Pestaña **Modelos de IA → API Keys** en el HUD | Soporta Gemini, OpenAI, Groq, Cloudflare Workers AI, Cursor y Ollama local. Ver guía en [docs/proveedores_ia_gratuitos.md](docs/proveedores_ia_gratuitos.md). |
| **Google Workspace** | Pestaña **Integraciones** → ingresar `Client ID` OAuth de escritorio y pulsar **Conectar Google** | Habilita Calendar, Gmail y Drive vía OAuth 2.0 PKCE. |
| **GitHub** | Pestaña **Integraciones** → Token personal (solo lectura) | Búsqueda de repositorios, issues, PRs y código. |
| **Spotify** | Pestaña **Integraciones** → `Client ID` de Spotify Developer | Control de reproducción vía PKCE. |
| **Voz Cloud (opcional)** | Pestaña **Configuración → Voz y Apariencia** | Cartesia o ElevenLabs; si faltan, usa Piper local o Windows TTS. |

---

## 🔒 Seguridad y Privacidad

- **Datos fuera del código:** las bases SQLite (`memoria.db`, `chats.db`, `automations.db`) y preferencias se guardan en `%USERPROFILE%\.jarvis` (o en `JARVIS_DATA_DIR`).
- **Protección de secretos:** `memory_system.py` detecta y bloquea automáticamente el guardado de API keys, tokens o contraseñas en la memoria.
- **Control granular y confirmaciones:** acciones sensibles (eliminar archivos/recuerdos, enviar correos, modificar eventos o ejecutar diagnósticos) requieren confirmación explícita.
- **HUD local autenticado:** el servidor web escucha únicamente en `127.0.0.1`, exige token por sesión y valida cabecera `Host`.
- **Servicio Windows sin puertos:** la comunicación con `automation_service.py` usa **Windows Named Pipe** autenticada por token local.

---

## 🧪 Pruebas y Compilación

### Ejecutar la suite de pruebas

```powershell
# Suite modular principal (usa bases temporales y mocks, sin credenciales reales)
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v

# Pruebas de preferencias de usuario
.\venv\Scripts\python.exe -m unittest test_preferencias_usuario.py -v
```

### Compilar ejecutable portable para Windows

```powershell
.\build_exe.bat
```

Genera `dist\Jarvis.exe` mediante PyInstaller ([Jarvis.spec](Jarvis.spec)), incluyendo `hud/`, `skills/` y soporte `--automation-service`. Más detalles en [docs/ARQUITECTURA_Y_DISTRIBUCION.md](docs/ARQUITECTURA_Y_DISTRIBUCION.md).

---

## 🗺️ Roadmap

- [x] Arquitectura modular con memoria estructurada en SQLite
- [x] Chats recientes persistentes con resúmenes automáticos y contexto cruzado
- [x] Sistema de habilidades independientes con permisos y logs
- [x] Integración OAuth 2.0 PKCE con Google Calendar, Gmail y Drive
- [x] Servicio persistente de automatizaciones en Windows vía Named Pipe
- [ ] Mejorar precisión del *wake word* y cancelación de eco según hardware
- [ ] Ampliar integraciones externas y flujos multi-agente
- [ ] Instalador Windows completo y actualizaciones automáticas

---

<div align="center">

**Desarrollado por [Ezequiel Gallardo](https://github.com/Ezegallardo0)**

<img src="jarvis.ico" alt="JARVIS" width="48" />
<br />
<sub><b>J.A.R.V.I.S.</b> · Inteligencia, Contexto y Control Local</sub>

</div>
