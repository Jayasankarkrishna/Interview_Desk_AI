# Build Interview Desk from start to finish

Interview Desk is a separate Windows desktop learning project. It listens to your selected audio source, converts speech into text, retrieves relevant resume and job-description passages, and streams a suggested answer into a floating window. It also requests Windows screen-capture exclusion for its own main window.

The application uses local models through Ollama. No paid inference API key is needed.

## 1. Understand the files

| File | Responsibility |
| --- | --- |
| app.py | Desktop window, controls, resume/JD input, and session state |
| audio.py | Audio capture, speech/pause segmentation, and resampling |
| engine.py | Whisper transcription, document retrieval, and Ollama answers |
| capture.py | Windows capture-exclusion setting and readback |
| style.qss | Desktop colors, spacing, and typography |
| requirements.txt | Python packages to install |

Typed question flow is question → document search → language model → streamed answer.

Voice flow adds audio capture → speech segment → Whisper transcript before that same question flow.

## 2. Check your computer

Use Windows 10 version 2004 or later, or Windows 11, with 64-bit Python 3.12. Open Command Prompt and run:

```cmd
python --version
ollama --version
ollama list
```

Your existing qwen2.5:1.5b and all-minilm:latest models are suitable starting points. An 8 GB laptop will share memory among Windows, the meeting app, Python, and the models. Actual response times need measuring.

## 3. Extract the project

Extract Interview_Desk.zip into Documents. Find the folder containing app.py.

Your folder can look like:

```text
C:\Users\User\Documents\Interview_Desk
```

If extraction creates a nested folder, open the inner folder containing app.py. Keep the included files together.

## 4. Install the packages

In Command Prompt, change to that folder and run each command separately:

```cmd
cd /d "%USERPROFILE%\Documents\Interview_Desk"
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

PySide6 creates the desktop window. PyAudioWPatch captures Windows audio. Faster-whisper handles speech recognition. NumPy and SciPy handle vectors and audio conversion. pypdf and python-docx read resume files.

If a package installation fails, preserve the full error and check that this virtual environment uses 64-bit Python 3.12. Errors involving Qt plugin loading or DLLs need the actual error text to diagnose.

## 5. Prepare the models

Keep Ollama running. Download the following only if they are missing:

```cmd
ollama pull qwen2.5:1.5b
ollama pull all-minilm
```

| Model | Purpose |
| --- | --- |
| qwen2.5:1.5b | Writes suggested answers |
| all-minilm:latest | Embeds resume/JD text and searches it by meaning |
| Whisper tiny.en | Transcribes English audio |

Whisper downloads automatically into this project's .speech_models folder on the first voice request. That first download needs internet access. Recognition is local after the files are available.

To download it before testing audio:

```cmd
.venv\Scripts\python.exe -c "from pathlib import Path; from faster_whisper import WhisperModel; WhisperModel('tiny.en',device='cpu',compute_type='int8',download_root=str(Path('.speech_models').resolve())); print('Speech model ready')"
```

## 6. Start the desktop app

```cmd
.venv\Scripts\python.exe app.py
```

A desktop window opens. Keep the terminal open while the app is running. Click Check models and verify that both Ollama models are listed as ready.

The main window starts with Always on top enabled. Resize it using the normal window edges and move it beside your work.

## 7. Test a typed question first

Enter this in Question, then click Answer now:

```text
Explain the difference between authentication and authorization.
```

Expected result: the suggested-answer panel streams a response. Completion time appears under the answer.

This checks Ollama connectivity and answer generation before adding audio.

If no resume is supplied, the prompt asks for a general explanation. It asks the model to avoid inventing personal work history. Review generated claims before using them.

## 8. Add your resume and job description

In Resume, paste your actual resume text or paste an absolute PDF, DOCX, TXT, or MD file path into the file-path box and click Load resume file.

Example:

```text
C:\Users\User\Documents\My_Resume.pdf
```

In Job description, paste the target role's description.

Ask:

```text
Which of my listed skills are relevant to this role?
```

The first question after editing these fields builds an embedding index in memory. Later questions reuse it until the source text changes.

The index retrieves a small set of passages, so broad summaries can miss details. DOCX extraction includes paragraphs and tables. Scanned PDFs need OCR. Complex PDF columns and Word text boxes can affect extraction. Check the loaded text before relying on it.

## 9. Test microphone transcription

Select Microphone and click Start listening. Say a short question in English, then pause for roughly two seconds.

The app finishes a speech segment after about 1.1 seconds of quiet. Whisper transcribes it. With Auto-draft after speech selected, the model drafts an answer automatically.

Use the Transcript tab to inspect recognized words. You can edit the question and click Answer now if recognition is wrong.

Stop listening before changing the input source or speech threshold. Lower the threshold for quiet speech and raise it if background noise repeatedly triggers segments.

## 10. Test system-output audio

Select System output and click Start listening.

Play a recorded spoken question on your computer. The selected source captures audio sent to the default Windows playback device, including headphones. It captures other applications using that same output too.

Use the same playback device in your meeting application and Windows. If the Audio level meter stays at zero during playback, check output routing, volume, and whether the call uses a different device. Restart listening after changing devices.

This prototype processes completed speech segments. It does not identify individual speakers or reliably distinguish every question from ordinary conversation. Statements can trigger suggested replies. Long continuous speech is split after about 25 seconds. Stop listening discards a partial segment that has not reached a pause.

Transcription and generation run serially in the background. Up to three tasks wait. If input arrives faster than processing, the app reports a full queue and skips that question. Pause audio, cancel the backlog, or type the question manually.

## 11. Test entire-screen capture exclusion

The checkbox Exclude this window from supported captures calls Windows SetWindowDisplayAffinity with WDA_EXCLUDEFROMCAPTURE on this application's own top-level window. The app also reads back the setting.

A message that Windows accepted exclusion confirms the setting was applied. The receiving view must be tested separately.

1. Start a test meeting using your intended meeting application.
2. Join from another device or ask a test participant to observe the shared view.
3. Share the entire screen from the Windows computer.
4. Move Interview Desk across that screen while watching the receiving device.
5. Confirm what appears there. Check both preview and recording if those are part of your intended workflow.
6. Turn exclusion off temporarily during the test to compare behavior.
7. Turn it on again and repeat after changing meeting-app versions or capture settings.

Windows documents support for this value starting with Windows 10 version 2004. Support depends on the capture path and desktop composition. It does not guarantee exclusion from every capture method. The terminal, taskbar, and other applications have their own visibility behavior. This implementation applies to Interview Desk's main window.

If Windows rejects the setting or the recipient sees the app, treat exclusion as unverified for that setup. Keep the displayed error and record the Windows build, meeting application version, and capture settings for diagnosis.

## 12. Save and stop

Save session writes the transcript and completed question/answer pairs into a local sessions folder. Audio segments stay in memory and are not exported.

Clear session stops listening, cancels queued work, clears the displayed transcript and answers, and starts a fresh session with the resume and JD fields available.

Cancel response requests cancellation. A blocked local inference request can take up to its 120-second read timeout to return. Closing the window stops capture and signals the background worker to stop.

## How to verify the first version

| Test | Expected observation |
| --- | --- |
| Typed technical question | A streamed response and completion time |
| Resume/JD question | Suggestions grounded in supplied experience |
| Microphone question | A readable transcript after a speech pause |
| System-output question | The recording's question appears in Transcript |
| Exclusion enabled | Windows accepts the request and the receiving device is separately checked |
| Exclusion disabled | Receiving-device behavior changes where the capture path supports it |
| Stop and restart listening | The device opens again without restarting the application |
| Clear during an answer | Old queued responses do not repopulate the cleared session |
| Save session | A JSON file appears in sessions |
| Ollama stopped | A visible connection error rather than a frozen window |

Automated checks exercise segmentation, resampling, mocked Windows flag readback, document retrieval, streamed local HTTP responses, cancellation bookkeeping, and the desktop's typed-question entry point. Real Windows audio devices, Whisper transcription quality, meeting-app exclusion, and latency on your laptop remain to be verified.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Connection refused on port 11434 | Start Ollama and click Check models |
| Missing model | Run the corresponding ollama pull command |
| First transcription stays loading | Check the initial Whisper model download and internet connection |
| No microphone input | Check Windows microphone permissions and the default input device |
| System output stays silent | Match the meeting playback device to the Windows default |
| Words are cut off | Avoid long pauses inside one question, or edit the detected question manually |
| Frequent unrelated answers | Stop other playback, increase the threshold, or turn off Auto-draft |
| Slow answers | Test the model directly, close memory-heavy apps, and keep questions and documents short |
| Capture exclusion fails | Check Windows build and test the actual meeting capture path |

## Official references

- [Windows capture exclusion](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity)
- [PyAudioWPatch Windows audio capture](https://github.com/s0d3s/PyAudioWPatch)
- [Faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [Ollama chat API](https://docs.ollama.com/api/chat)
- [Ollama embedding API](https://docs.ollama.com/api/embed)
