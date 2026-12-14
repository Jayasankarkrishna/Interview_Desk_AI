# Interview Desk

A local Windows desktop AI assistant that transcribes spoken questions, retrieves relevant resume and job-description passages, and streams suggested answers.

Built as a learning project using Python, PySide6, Ollama, and Faster-whisper.

## Features

- Typed questions and streamed answer suggestions.
- Microphone and Windows system-output audio capture.
- English speech transcription using Whisper tiny.en.
- Resume loading from PDF, DOCX, TXT, and Markdown files.
- Job-description text input.
- Retrieval-Augmented Generation (RAG) using local embeddings.
- Automatic drafting after a completed speech segment.
- Editable question field and manual answer generation.
- Floating window with an always-on-top option.
- Windows capture-exclusion request and setting readback.
- Audio level display and adjustable speech threshold.
- Background processing with a bounded task queue.
- Response cancellation and session clearing.
- Local JSON export of transcripts and completed responses.

## Technology stack

| Component | Technology |
| --- | --- |
| Desktop interface | Python and PySide6 |
| Language model | Qwen 2.5 1.5B through Ollama |
| Document embeddings | all-MiniLM through Ollama |
| Speech recognition | Faster-whisper with Whisper tiny.en |
| Windows audio capture | PyAudioWPatch |
| Vector similarity and audio processing | NumPy and SciPy |
| PDF extraction | pypdf |
| Word extraction | python-docx |
| Window capture settings | Windows SetWindowDisplayAffinity API |

## How it works

1. The user supplies a resume and job description.
2. A question is typed or captured from the selected audio source.
3. Speech is segmented at pauses and transcribed into text.
4. The resume and job description are split into overlapping text chunks.
5. all-MiniLM creates embeddings for the chunks and the question.
6. Vector similarity retrieves relevant evidence.
7. Qwen receives the question, recent conversation, and retrieved passages.
8. The suggested answer streams into the desktop window.

The embedding index is reused until the resume or job description changes. Without document context, the assistant generates a general response.

The prompt asks the model to use resume evidence for personal experience and avoid inventing employers, projects, years of experience, or results. Generated answers still require review.

## Requirements

- Windows 10 version 2004 or later, or Windows 11, for full capture-exclusion API support.
- Python 3.12, 64-bit.
- Ollama installed and running.
- The two Ollama models listed below.
- Internet access for package installation and initial model downloads.

The project uses local inference without a paid model API key. An 8 GB laptop is a starting point for these small models. Actual speed depends on available RAM, processor, graphics hardware, audio workload, and other running applications.

## Installation

Download the project files and keep them together in one folder, such as:

```text
C:\Users\User\Documents\Interview_Desk
```

Open **Command Prompt** in that folder and run each command separately:

```cmd
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start Ollama and download the required models if they are missing:

```cmd
ollama pull qwen2.5:1.5b
ollama pull all-minilm
ollama list
```

Whisper tiny.en downloads on the first voice request into the project's .speech_models folder. To download it in advance:

```cmd
.venv\Scripts\python.exe -c "from pathlib import Path; from faster_whisper import WhisperModel; WhisperModel('tiny.en',device='cpu',compute_type='int8',download_root=str(Path('.speech_models').resolve())); print('Speech model ready')"
```

## Run

```cmd
.venv\Scripts\python.exe app.py
```

A desktop window opens. Keep the terminal open while the application runs.

## Usage

### Test a typed question

Enter a question and select **Answer now**.

Example:

```text
Explain the difference between authentication and authorization.
```

### Add resume and role context

Paste resume text in the **Resume** tab, or paste an absolute file path and select **Load resume file**. Paste the job description in its tab.

Supported resume formats are text-based PDF, DOCX, TXT, and MD. Convert older .doc files to .docx. Scanned PDF pages require OCR before this application's text extraction can read them.

### Use voice

Select **Microphone** for spoken practice or **System output** for audio played through the default Windows playback device. Select **Start listening**, ask or play a question, and pause.

With **Auto-draft after speech** enabled, the assistant starts an answer after transcription. Turn this option off to review the transcript and generate answers manually.

The **Transcript** tab shows recognized speech. Edit the question field and select **Answer now** to correct a transcription.

Stop listening before changing the audio source or threshold.

### Save a session

Select **Save session** to export the transcript and completed responses as JSON into the local sessions folder.

Select **Clear session** to stop listening, cancel queued work, and clear the current transcript and conversation. Resume and job-description text remain available for the next session.

## Model roles

| Model | Responsibility |
| --- | --- |
| qwen2.5:1.5b | Generates suggested answers |
| all-minilm:latest | Creates vectors for document retrieval |
| Whisper tiny.en | Converts English audio into text |

Qwen and all-MiniLM are managed through Ollama. Whisper is downloaded separately by Faster-whisper.

## Project files

| File | Responsibility |
| --- | --- |
| app.py | Desktop interface, user actions, and session state |
| audio.py | Windows audio capture, pause detection, and resampling |
| engine.py | Speech recognition, retrieval, and Ollama requests |
| capture.py | Windows window-capture settings |
| style.qss | Desktop styling |
| requirements.txt | Python dependencies |
| START_HERE.md | Detailed setup and test walkthrough |

## Screen-capture exclusion

The application can request WDA_EXCLUDEFROMCAPTURE for its own main window through SetWindowDisplayAffinity. It reads back the setting and displays the result.

A successful API call confirms that Windows accepted the setting. Actual screen-sharing behavior must be checked from a receiving device using the intended meeting application and capture settings.

Microsoft documents this exclusion value starting with Windows 10 version 2004. Behavior depends on the capture path and desktop composition. Exclusion from every recording or capture method cannot be guaranteed.

The application's terminal, taskbar entry, and other windows have their own capture behavior.

## Current limitations

- Speech recognition is configured for English.
- Completed speech segments are processed after a pause.
- The application does not distinguish individual speakers.
- Other applications playing through the selected system-output device can also be captured.
- Statements can trigger replies when automatic drafting is enabled.
- Long continuous speech is split after approximately 25 seconds.
- Up to three tasks wait in the processing queue; a full queue is reported.
- Cancellation of a blocked local request can take until its read timeout.
- Retrieval uses selected passages, so broad document summaries can miss details.
- Complex PDF layouts and Word text boxes can affect text extraction.
- Model response quality and latency require testing on the target computer.

## Verification status

Local checks have exercised audio segmentation, resampling, document retrieval, streamed HTTP responses, cancellation bookkeeping, and the desktop typed-question flow using simulated model responses. The Windows capture wrapper has been tested with mocked API calls and flag readback.

Actual Windows audio capture, microphone behavior, Whisper recognition quality, meeting-app capture exclusion, and performance on the target laptop still require verification.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Ollama connection error | Start Ollama and select Check models |
| Missing model | Run the matching ollama pull command |
| First voice request takes time | Check the initial Whisper download |
| Audio meter stays at zero | Check permissions, volume, and playback/input device routing |
| Unrelated replies appear | Stop other playback, adjust the threshold, or disable automatic drafting |
| Slow answers | Compare with Ollama directly and check available memory |
| Capture setting rejected | Check the Windows build and the displayed error |
| App appears in the shared view | Verify the meeting application's actual capture behavior |

## References

- [Ollama](https://ollama.com/)
- [Ollama chat API](https://docs.ollama.com/api/chat)
- [Ollama embeddings API](https://docs.ollama.com/api/embed)
- [Faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch)
- [Qt for Python](https://doc.qt.io/qtforpython-6/)
- [Windows SetWindowDisplayAffinity](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity)
