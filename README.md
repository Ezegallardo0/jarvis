# J.A.R.V.I.S.
### Just A Rather Very Intelligent System

<p align="center">
  **Your personal AI. Your own system. Your control.**
</p>

<p align="center">
  Asistente personal inteligente para Windows, diseñado para conversar, aprender del contexto, gestionar información y ejecutar tareas mediante una arquitectura modular de inteligencia artificial.
</p>

---

## ◈ Overview

J.A.R.V.I.S. es un asistente personal de inteligencia artificial desarrollado en Python, con una interfaz de escritorio moderna y una arquitectura preparada para evolucionar.

Su objetivo es ofrecer una experiencia de interacción natural, combinando reconocimiento de voz, inteligencia artificial, memoria persistente, automatizaciones y herramientas del sistema.

No se trata únicamente de un chatbot: JARVIS está diseñado para convertirse en un entorno de asistencia personal capaz de comprender solicitudes, conservar contexto y colaborar en distintas tareas.

**Principios del proyecto:**

- Inteligencia artificial local como alternativa independiente de servicios externos.
- Interacción natural mediante voz y texto.
- Memoria persistente y conversaciones recuperables.
- Automatización controlada mediante herramientas.
- Arquitectura modular y extensible.
- Privacidad, seguridad y control del usuario.
- Independencia respecto de proveedores específicos.

---

## ◈ Core capabilities

| Sistema | Descripción |
|---|---|
| Voice Assistant | Interacción por voz y conversación continua |
| AI Engine | Gestión de modelos y proveedores de IA |
| Persistent Memory | Memoria organizada y persistente |
| Conversation System | Historial y recuperación de conversaciones |
| Agent System | Agentes especializados |
| Skills & Tools | Funcionalidades y herramientas extensibles |
| Automation Engine | Recordatorios y tareas automatizadas |
| Vision System | Análisis visual local bajo demanda |
| Desktop Control | Interacción controlada con Windows |
| HUD Interface | Interfaz gráfica centralizada |

### Voice Intelligence

JARVIS incorpora un sistema de voz modular:

- **Speech-to-Text:** Sherpa-ONNX para reconocimiento de voz local.
- **Wake Word:** detección de la palabra de activación mediante Sherpa-ONNX KeywordSpotter.
- **Voice Activity Detection:** detección de pausas y finalización de intervenciones.
- **Text-to-Speech:** Piper para generación de voz local.
- **Acoustic Echo Cancellation:** cancelación de eco mediante SpeexDSP.
- **Barge-in:** posibilidad de interrumpir las respuestas habladas.

El sistema también contempla un modo LIVE experimental mediante proveedores compatibles con audio bidireccional.

### Artificial Intelligence Engine

El motor de inteligencia permite trabajar con diferentes proveedores sin depender permanentemente de uno solo.

**Arquitectura prevista:**

1. Proveedor principal.
2. Proveedor secundario.
3. Proveedores alternativos.
4. Motor local mediante Ollama.

La selección de proveedores debe considerar calidad, velocidad, disponibilidad, privacidad y condiciones de uso.

Los servicios cloud son opcionales. La configuración debe permitir identificar claramente cuáles son gratuitos y cuáles pueden generar cargos.

### Memory & Context

La memoria está diseñada para conservar información útil entre sesiones.

Se organiza en diferentes áreas:

- Perfil.
- Preferencias.
- Proyectos.
- Tareas.
- Contexto.
- Conversaciones recientes.

El historial conversacional y la memoria permanente son sistemas separados.

### Agents, Skills & Tools

JARVIS utiliza una arquitectura extensible:

- **Agents:** especialistas que coordinan tareas.
- **Skills:** módulos independientes que amplían funcionalidades.
- **Tools:** herramientas concretas que permiten interactuar con el sistema.

Las acciones sensibles requieren autorización explícita.

### Desktop Intelligence

Con los permisos correspondientes, JARVIS puede:

- Abrir aplicaciones.
- Gestionar ventanas.
- Buscar archivos.
- Crear y editar documentos.
- Consultar información del sistema.
- Controlar determinadas funciones de Windows.
- Analizar capturas de pantalla bajo demanda.

Las acciones se encuentran sujetas a permisos, validaciones y confirmaciones.

---

## ◈ Interface

El HUD es el centro de operaciones de JARVIS.

Su diseño busca transmitir una experiencia tecnológica, clara y funcional, sin sacrificar la usabilidad.

**Secciones principales:**

| Sección | Función |
|---|---|
| Home | Panel principal y estado del sistema |
| Assistant | Interacción por voz |
| Chat | Conversaciones |
| Recent Chats | Historial |
| Memory | Gestión de recuerdos |
| Projects | Organización de proyectos |
| Agents | Administración de agentes |
| Automations | Tareas programadas |
| Integrations | Servicios externos |
| AI Models | Modelos y proveedores |
| Logs | Diagnóstico y actividad |
| Settings | Configuración general |

---

## ◈ Technology stack

| Tecnología | Responsabilidad |
|---|---|
| Python | Backend y lógica principal |
| Ollama | Inferencia local |
| Sherpa-ONNX | Reconocimiento de voz |
| Piper | Síntesis de voz |
| SpeexDSP | Cancelación acústica de eco |
| HTML / CSS / JavaScript | Interfaz HUD |
| SQLite | Persistencia local |
| Git / GitHub | Control de versiones |

---

## ◈ Architecture

JARVIS se desarrolla con una arquitectura modular para separar responsabilidades y facilitar futuras ampliaciones.

```text
JARVIS/
│
├── launcher.py
├── main.py
├── brain.py
├── config.py
│
├── AI ENGINE/
│   ├── ai_providers.py
│   ├── ai_provider_config.py
│   ├── ollama_manager.py
│   └── ai_provider_ensemble.py
│
├── VOICE SYSTEM/
│   ├── voice.py
│   ├── voice_state.py
│   ├── wake_word.py
│   └── audio_aec.py
│
├── MEMORY & CHAT/
│   ├── chat_system.py
│   └── file_intelligence.py
│
├── INTERFACE/
│   ├── ui.py
│   └── hud/
│       └── index.html
│
├── AUTOMATION/
│   └── tools.py
│
├── TESTS/
│   └── tests/
│
├── docs/
│
├── requirements.txt
├── run.bat
├── run.vbs
└── README.md
```

*Estructura conceptual: los nombres y directorios deben mantenerse sincronizados con el repositorio real.*

---

## ◈ Installation

### Requirements

- Windows 10/11.
- Python 3.10 o superior.
- Micrófono y dispositivo de salida de audio.
- Conexión a Internet para descargas y servicios externos.
- Ollama para utilizar inteligencia artificial local.

### 1. Clone the repository

```bash
git clone https://github.com/Ezegallardo0/jarvis.git
cd jarvis
```

### 2. Create virtual environment

```bash
python -m venv venv
```

### 3. Activate environment

```bash
venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure local AI

Instalá Ollama desde:

https://ollama.com

Descargá el modelo:

```bash
ollama pull qwen2.5:3b
```

### 6. Download speech recognition model

```bash
python download_sherpa_model.py
```

### 7. Launch JARVIS

```bash
run.vbs
```

También podés iniciar desde la terminal:

```bash
python main.py
```

---

## ◈ Privacy & Security

La privacidad es uno de los principios centrales del proyecto.

- Reconocimiento de voz tradicional procesado localmente.
- Síntesis de voz local mediante Piper.
- Memoria almacenada localmente.
- Credenciales protegidas mediante el Administrador de credenciales de Windows.
- Interfaz local protegida mediante token de sesión.
- Permisos explícitos para acciones sensibles.
- Análisis visual local mediante Ollama.
- Control de las integraciones externas.

**Importante:** cuando se utiliza un proveedor cloud, los mensajes y el contexto enviado se procesan en sus servidores y están sujetos a sus respectivas políticas. El uso de servicios externos debe ser transparente y configurable.

---

## ◈ Hardware

### Development environment

Configuración utilizada durante el desarrollo:

- AMD Ryzen 5 5600X.
- 32 GB DDR4 RAM.
- AMD Radeon RX 580 8 GB.
- Windows 11.

La aceleración GPU depende de la compatibilidad del backend y del modelo seleccionado. No se garantiza aceleración mediante la RX 580.

### Future architecture

El proyecto contempla una futura arquitectura cliente-servidor:

- Un equipo dedicado al procesamiento central.
- Otros dispositivos conectados mediante red local.
- Posibles clientes para Windows y dispositivos móviles.

Esta arquitectura es una dirección de desarrollo, no una funcionalidad remota actualmente garantizada.

---

## ◈ Development roadmap

<text>Los siguientes objetivos representan la evolución prevista del proyecto, no una declaración de funcionalidades ya terminadas.</text>

- [x] Backend conversacional.
- [x] Interfaz HUD.
- [x] Reconocimiento de voz local.
- [x] Síntesis de voz local.
- [x] Integración con Ollama.
- [x] Historial de conversaciones.
- [x] Memoria persistente.
- [x] Sistema de agentes.
- [x] Sistema de herramientas.
- [x] Gestión de modelos locales.
- [x] Activación por palabra clave implementada.
- [ ] Validación completa de conversación continua.
- [ ] Optimización de calidad y latencia de voz.
- [ ] Validación acústica de cancelación de eco.
- [ ] Selección automática de proveedores gratuitos.
- [ ] Integraciones OAuth completas.
- [ ] Servidor central para múltiples dispositivos.
- [ ] Cliente móvil.

---

## ◈ Project status

**Active Development**

JARVIS continúa en desarrollo. Algunas funcionalidades están implementadas y otras permanecen en fase experimental o requieren validación en hardware real.

La estabilidad, privacidad y coherencia de la experiencia tienen prioridad sobre la incorporación acelerada de nuevas funcionalidades.

---

## ◈ Philosophy

> A system should not simply respond. It should understand, remember, adapt and assist.

JARVIS nace con una idea: construir un asistente personal que evolucione junto con su usuario.

Un sistema modular, inteligente y adaptable, donde la tecnología trabaje en segundo plano para hacer más simples las tareas cotidianas.

**Not just an assistant. Your own intelligent system.**

---

<p align="center">
  **J.A.R.V.I.S.**
  <br/>
  <sub>Personal AI System · Windows · Active Development</sub>
</p>