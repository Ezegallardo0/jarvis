# J.A.R.V.I.S.

### Just A Rather Very Intelligent System

\<p align="center"> \<img src="jarvis.ico" alt="JARVIS" width="160"> \</p>

\<p align="center"> \<strong>Your personal AI assistant.\</strong>\<br> Intelligence, voice interaction and automation — in one place. \</p>

\<p align="center"> \<a href="[https://github.com/Ezegallardo0/jarvis](https://github.com/Ezegallardo0/jarvis)"> \<img src="[https://img.shields.io/badge/PROJECT-J.A.R.V.I.S.-111827?style=flat-square&labelColor=05070D](https://img.shields.io/badge/PROJECT-J.A.R.V.I.S.-111827?style=flat-square&labelColor=05070D)" alt="Project"> \</a> \<img src="[https://img.shields.io/badge/PYTHON-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white](https://img.shields.io/badge/PYTHON-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)" alt="Python"> \<img src="[https://img.shields.io/badge/PLATFORM-WINDOWS-0078D4?style=flat-square&logo=windows&logoColor=white](https://img.shields.io/badge/PLATFORM-WINDOWS-0078D4?style=flat-square&logo=windows&logoColor=white)" alt="Windows"> \<img src="[https://img.shields.io/badge/AI-LOCAL%20%2B%20CLOUD-7C3AED?style=flat-square](https://img.shields.io/badge/AI-LOCAL%20%2B%20CLOUD-7C3AED?style=flat-square)" alt="AI"> \<img src="[https://img.shields.io/badge/STATUS-ACTIVE%20DEVELOPMENT-E6A23C?style=flat-square](https://img.shields.io/badge/STATUS-ACTIVE%20DEVELOPMENT-E6A23C?style=flat-square)" alt="Status"> \</p>

\<p align="center"> \<a href="#about">About\</a> · \<a href="#features">Features\</a> · \<a href="#technology">Technology\</a> · \<a href="#installation">Installation\</a> · \<a href="#roadmap">Roadmap\</a> \</p>

---

## About

**J.A.R.V.I.S.** is a Windows desktop AI assistant designed to make human-computer interaction more natural, intelligent and personal.

It combines voice conversations, AI models, persistent memory, application control and automation in a unified desktop environment.

Built with a modular architecture, JARVIS can work with local AI models or connect to external providers, allowing flexibility between privacy, performance and capabilities.

The vision is to create more than a chatbot: an assistant that understands context, remembers relevant information, interacts with the system and grows through new capabilities.

## Interface

\<p align="center"> \<i>JARVIS Desktop Environment\</i> \</p>

\<p align="center"> \<!-- Add a real application screenshot here --> \<img src="assets/screenshots/dashboard.png" alt="JARVIS Dashboard" width="92%"> \</p>

\<p align="center"> \<sub>Application interface preview\</sub> \</p>

---

## Features

### Voice-first interaction

- Natural voice conversations.
- Local speech recognition with Sherpa-ONNX.
- Local text-to-speech with Piper.
- Optional wake word activation.
- Voice activity and pause detection.
- Speech interruption support.
- Experimental acoustic echo cancellation.

### AI engine

- Local model execution through Ollama.
- Support for configurable cloud AI providers.
- Model selection and management.
- Centralized assistant context.
- Flexible provider configuration.

### Memory & conversations

- Persistent conversation history.
- Recent chats and conversation recovery.
- Long-term memory for relevant information.
- User preferences and contextual information.
- Project-oriented context.

### Automation & system interaction

- Application launching.
- File and document assistance.
- Supported system operations.
- Reminders and scheduled tasks.
- Browser and web-related actions.
- Permission-based execution of sensitive operations.

### Modular capabilities

- Agents for specialized tasks.
- Skills and extensible functionality.
- External service integrations.
- Activity logs and system information.
- Configurable assistant behavior.

---

## Technology

JARVIS combines local technologies with optional external services.

| Layer              | Technology                                                                 |
| ------------------ | -------------------------------------------------------------------------- |
| Core               | Python                                                                     |
| Local AI           | Ollama                                                                     |
| Speech recognition | Sherpa-ONNX                                                                |
| Text-to-speech     | Piper                                                                      |
| Audio processing   | SoundDevice, SpeexDSP                                                      |
| Interface          | Desktop HUD                                                                |
| Cloud AI           | Gemini, OpenAI, Groq, Cloudflare Workers AI and other configured providers |
| Testing            | Pytest                                                                     |

### Local-first architecture

Whenever supported, JARVIS uses local components for speech recognition, voice synthesis and AI inference.

Cloud providers are optional and can be configured according to the desired capabilities.

---

## Architecture

```text
                    J.A.R.V.I.S.
                         │
                 ┌───────▼───────┐
                 │  Desktop HUD  │
                 └───────┬───────┘
                         │
                 ┌───────▼───────┐
                 │ Assistant Core│
                 └───────┬───────┘
                         │
       ┌─────────────────┼─────────────────┐
       │                 │                 │
 ┌─────▼─────┐     ┌─────▼─────┐     ┌─────▼─────┐
 │ AI Engine │     │Voice Engine│    │   Memory  │
 │           │     │            │    │           │
 │ Ollama    │     │ Sherpa     │    │ Context   │
 │ Cloud APIs│     │ Piper      │    │ History   │
 └─────┬─────┘     └─────┬─────┘    └─────┬─────┘
       │                 │                 │
       └─────────────────┼─────────────────┘
                         │
                 ┌───────▼───────┐
                 │ Tools & Agents│
                 │ Integrations  │
                 └───────────────┘
```

The architecture is designed to keep the interface, AI providers, audio pipeline, memory and tools independently extensible.

---

## Installation

### Requirements

- Windows 10 or Windows 11 (64-bit).
- Python 3.10 or newer.
- Git.
- Ollama (for local AI inference).
- A compatible AI model or configured cloud provider.

### 1. Clone the repository

```bash
git clone https://github.com/Ezegallardo0/jarvis.git
cd jarvis
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

```powershell
.\venv\Scripts\activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Ollama

Install [Ollama](https://ollama.com/) and download a compatible model:

```bash
ollama pull qwen2.5:3b
```

Make sure Ollama is running before launching JARVIS.

### 5. Download the speech recognition model

```bash
python download_sherpa_model.py
```

### 6. Launch

```bash
python launcher.py
```

Additional components, such as the optional wake word model, can be downloaded separately when needed.

---

## Configuration

JARVIS provides configuration options for its AI providers, models, voice engine and application behavior.

Depending on the selected configuration, you may need:

- An installed Ollama model.
- API credentials for cloud providers.
- A configured microphone and audio output device.
- Additional downloaded speech or voice models.

Keep API credentials private. Never commit personal tokens, passwords or environment files to the repository.

---

## Privacy & Security

Privacy and user control are important parts of the project.

- Local speech recognition.
- Local voice synthesis.
- Local AI inference through Ollama.
- Configurable permissions for supported operations.
- Confirmation for sensitive actions.
- Restricted access to configured directories.
- Local interface bound to loopback.

**Cloud services:** When a cloud provider is selected, relevant prompts or extracted content may be transmitted to that provider. Local processing and cloud processing should not be considered equivalent.

---

## Development Status

JARVIS is actively evolving. Some capabilities are experimental or depend on external configuration and hardware.

| Component                      | Status             |
| ------------------------------ | ------------------ |
| Desktop HUD                    | Implemented        |
| Ollama integration             | Implemented        |
| Cloud AI providers             | Supported          |
| Sherpa-ONNX speech recognition | Implemented        |
| Piper voice synthesis          | Implemented        |
| Conversation history           | Implemented        |
| Persistent memory              | Implemented        |
| Agents and automations         | In development     |
| Wake word detection            | Experimental       |
| Acoustic echo cancellation     | Hardware-dependent |
| External integrations          | Partial            |
| Remote device architecture     | Planned            |

---

## Roadmap

The long-term goal is to evolve JARVIS into a modular personal AI ecosystem.

- [ ] Improve natural voice conversation and interruption handling.
- [ ] Improve wake word reliability.
- [ ] Expand persistent memory and contextual understanding.
- [ ] Expand the skills and agents system.
- [ ] Improve automation reliability.
- [ ] Expand external service integrations.
- [ ] Improve resource management and performance.
- [ ] Explore multi-device architecture.
- [ ] Develop additional client interfaces.

---

## Project

**Developer:** Ezequiel Gallardo

**Repository:** [github.com/Ezegallardo0/jarvis](https://github.com/Ezegallardo0/jarvis)

Built as a personal project focused on artificial intelligence, Python development, automation and human-computer interaction.

\<p align="center">
&#x20; \<img src="jarvis.ico" alt="JARVIS" width="64">
&#x20; \<br>
&#x20; \<strong>J.A.R.V.I.S.\</strong>
&#x20; \<br>
&#x20; \<sub>Intelligence. Context. Control.\</sub>
\</p>
