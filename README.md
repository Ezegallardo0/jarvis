# J.A.R.V.I.S.

<p align="center">
  <img src="assets/jarvis-logo.png" alt="JARVIS Logo" width="190">
</p>

<h3 align="center">Just A Rather Very Intelligent System</h3>

<p align="center">
  A personal AI assistant designed to understand, assist, and evolve with you.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Platform-Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/AI-Local%20%26%20Cloud-8A2BE2?style=for-the-badge" alt="AI">
  <img src="https://img.shields.io/badge/Status-In%20Development-orange?style=for-the-badge" alt="Status">
</p>

<p align="center">
  <a href="#-overview">Overview</a> •
  <a href="#-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-installation">Installation</a> •
  <a href="#-roadmap">Roadmap</a>
</p>

---

## ◈ Overview

**J.A.R.V.I.S.** is a personal desktop AI assistant built to bring natural interaction, intelligent automation, and personalized assistance into a single application.

Designed around a modern interface and a modular architecture, JARVIS combines local AI technologies with optional cloud providers to create an assistant that can communicate, manage information, interact with applications, and assist with everyday tasks.

The goal is simple:

> Build an assistant that doesn't just respond to commands — it understands context, remembers relevant information, and becomes more useful over time.

## ◈ Interface

<p align="center">
  <img src="assets/screenshots/dashboard.png" alt="JARVIS Dashboard" width="90%">
</p>

<p align="center">
  <i>Main dashboard — replace this image with an actual application screenshot.</i>
</p>

## ◈ Features

<table>
  <tr>
    <td width="50%">
      <h3>◉ Voice Interaction</h3>
      Natural voice conversations with speech recognition, text-to-speech, wake word support, and interruption handling.
    </td>
    <td width="50%">
      <h3>◈ AI Intelligence</h3>
      Connect local models through Ollama or use supported cloud AI providers.
    </td>
  </tr>
  <tr>
    <td>
      <h3>▤ Persistent Memory</h3>
      Store relevant information, preferences, projects, and context across conversations.
    </td>
    <td>
      <h3>⌘ Intelligent Automation</h3>
      Interact with applications, files, system functions, and supported workflows.
    </td>
  </tr>
  <tr>
    <td>
      <h3>▧ Agents & Skills</h3>
      Modular capabilities designed to expand what JARVIS can do.
    </td>
    <td>
      <h3>◷ Automations</h3>
      Create reminders and scheduled tasks for recurring activities.
    </td>
  </tr>
</table>

### More capabilities

- **Recent conversations:** revisit previous chats and continue where you left off.
- **Project context:** organize information around ongoing projects.
- **Model management:** configure and manage available AI models.
- **File assistance:** extract and work with supported document formats.
- **Screen understanding:** optional local visual analysis.
- **Integrations:** connect supported external services and applications.
- **Activity logs:** inspect relevant events and system activity.

## ◈ Architecture

JARVIS follows a modular architecture designed to keep its main components independent and extensible.

```text
                    ┌──────────────────────┐
                    │      J.A.R.V.I.S.    │
                    │    Desktop Interface │
                    └──────────┬───────────┘
                               │
                    ┌──────────▼───────────┐
                    │   Assistant Core     │
                    │ Context & Intent     │
                    └──────────┬───────────┘
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
   ┌──────▼──────┐      ┌──────▼──────┐      ┌──────▼──────┐
   │  AI Engine  │      │ Voice Engine│      │ Memory Core │
   │ Ollama/API  │      │ STT / TTS   │      │ Persistence │
   └─────────────┘      └─────────────┘      └─────────────┘
          │                    │                    │
          └────────────────────┼────────────────────┘
                               │
                    ┌──────────▼───────────┐
                    │ Tools, Agents &      │
                    │ Integrations         │
                    └──────────────────────┘
```

### Technology stack

| Component | Technology |
|---|---|
| Core | Python |
| Local AI | Ollama |
| Speech recognition | Sherpa-ONNX |
| Voice synthesis | Piper |
| Audio processing | SoundDevice / SpeexDSP |
| Interface | Desktop HUD |
| Cloud AI | Supported external providers |
| Persistence | Local application storage |

## ◈ AI Providers

JARVIS supports a combination of local and cloud-based AI services.

| Provider | Availability |
|---|---|
| Ollama | Local model execution |
| Google Gemini | Cloud provider |
| OpenAI | Cloud provider |
| Groq | Cloud provider |
| Cloudflare Workers AI | Cloud provider |
| Cursor | Supported provider integration |

Provider availability depends on configuration, credentials, and model compatibility.

## ◈ Voice System

Voice interaction is one of the central components of JARVIS.

**Speech recognition**
- Sherpa-ONNX for local speech recognition.
- Spanish recognition model.
- Optional wake word detection.

**Voice synthesis**
- Piper for local text-to-speech.
- Optional external voice providers.

**Audio interaction**
- Voice activity detection.
- Conversation pause detection.
- Speech interruption support.
- Optional acoustic echo cancellation.
- Configurable listening behavior.

Some audio capabilities depend on the microphone, playback device, and system configuration. Wake word detection and echo cancellation are still subject to real-world testing.

## ◈ Installation

### Requirements

- Windows 10/11 (64-bit).
- Python 3.10 or newer.
- [Git](https://git-scm.com/).
- [Ollama](https://ollama.com/).
- A compatible local model or configured cloud provider.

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

### 4. Configure the local AI model

Install Ollama and download a compatible model:

```bash
ollama pull qwen2.5:3b
```

Make sure Ollama is running before launching JARVIS.

### 5. Download the speech recognition model

```bash
python download_sherpa_model.py
```

### 6. Launch JARVIS

Use the project's launcher:

```bash
python launcher.py
```

> Additional components, such as the optional wake word model, may require separate downloads. Follow the instructions displayed by the application.

## ◈ Project Structure

```text
JARVIS/
│
├── assets/                 # Images and interface resources
├── hud/                    # Desktop interface
├── tests/                  # Automated tests
│
├── launcher.py             # Application entry point
├── config.py               # Application configuration
├── voice.py                # Voice interaction
├── wake_word.py            # Wake word detection
├── audio_aec.py            # Audio echo cancellation
├── download_sherpa_model.py
├── download_wake_word_model.py
│
├── requirements.txt
└── README.md
```

*The structure above represents the main application components; additional modules may exist in the repository.*

## ◈ Privacy & Security

JARVIS is designed with local-first operation in mind.

- Local speech recognition through Sherpa-ONNX.
- Local voice synthesis through Piper.
- Local model execution through Ollama.
- Configurable application permissions.
- Confirmation for sensitive operations.
- Restricted access to configured directories.
- Local application interface bound to loopback.

**Important:** Using a cloud AI provider means that relevant prompts or extracted content may be sent to that provider. Optional integrations and external services have their own data-handling requirements.

## ◈ Development Status

JARVIS is an actively developed project. Features may have different levels of maturity.

| Module | Status |
|---|---|
| Desktop interface | Implemented |
| Local AI with Ollama | Implemented |
| Cloud AI providers | Supported |
| Local speech recognition | Implemented |
| Local voice synthesis | Implemented |
| Persistent conversations | Implemented |
| Memory system | Implemented |
| Agents and automations | In development |
| Wake word | Experimental |
| Acoustic echo cancellation | Hardware-dependent |
| External integrations | Partial |
| Remote client architecture | Planned |

## ◈ Roadmap

- [ ] Improve natural voice conversations.
- [ ] Refine wake word detection and activation.
- [ ] Improve interruption handling and audio reliability.
- [ ] Expand long-term memory and contextual understanding.
- [ ] Expand the skills and agents ecosystem.
- [ ] Improve automation reliability.
- [ ] Expand external service integrations.
- [ ] Develop a distributed architecture for multiple devices.
- [ ] Improve performance and resource management.

## ◈ Contributing

JARVIS is an evolving personal AI project. Suggestions, bug reports, and contributions are welcome.

If you find an issue or have an idea, open a GitHub issue with the relevant details.

## ◈ Author

<p align="center">
  <b>Ezequiel Gallardo</b><br>
  Software Development Student · AI & Automation Enthusiast
  <br><br>
  <a href="https://github.com/Ezegallardo0">GitHub</a> •
  <a href="https://github.com/Ezegallardo0/jarvis">Repository</a>
</p>

---

<p align="center">
  <b>J.A.R.V.I.S.</b><br>
  <i>Intelligence. Context. Control.</i>
</p>