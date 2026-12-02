# Resume File Assistant

A Python command-line assistant for reading, searching, and summarizing local resumes in PDF, TXT, and DOCX formats. It uses the OpenAI SDK to call Groq’s OpenAI-compatible API. The filesystem tools run locally and send their results, including extracted text or search excerpts, to Groq for the answer. [Groq API compatibility](https://console.groq.com/docs/openai)

## Setup

You need Python 3.11 or later and a Groq API key. [Groq API keys](https://console.groq.com/keys)

1. From the repository root, create a virtual environment and install the dependencies.

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   python -m pip install -r requirements.txt
   ```

   On Windows PowerShell, use `py -3 -m venv venv` and `venv\Scripts\Activate.ps1` before installing the dependencies.

2. Create a `.env` file in the repository root. Replace the placeholder with your Groq API key. `DEFAULT_MODEL` accepts a Groq model that supports local tool calling. You can also set both variables in your shell environment. [Groq tool-calling guide](https://console.groq.com/docs/tool-use/local-tool-calling)

   ```dotenv
   GROQ_API_KEY=your_groq_api_key
   DEFAULT_MODEL=openai/gpt-oss-120b
   ```

3. Put your resume files in a `resumes/` directory under the repository root. The summary example uses a file named `resume_john_doe.pdf`.

## Usage

Run one quoted request at a time.

```bash
python llm_file_assistant.py "Read all resumes in the resumes folder"
python llm_file_assistant.py "Find resumes mentioning Python experience"
python llm_file_assistant.py "Create a summary file for resume_john_doe.pdf"
```

The summary example saves `resumes/resume_john_doe_summary.txt` when the resume is in `resumes/`. To choose a different filename, include the destination in your request.

File paths are relative to the current working directory by default. Use `--root` to select a different directory. The tool dispatcher accepts paths within that directory.

```bash
python llm_file_assistant.py --root /path/to/resume-folder "Read all resumes in ."
```

## Tools

The CLI validates model arguments, dispatches them to the local tools, and sends the results back to the model. [CLI source](llm_file_assistant.py) · [Filesystem tools source](fs_tools.py)

| Tool | Result |
| --- | --- |
| `read_file(filepath)` | Extracted text, file type, size, and PDF page count. |
| `list_files(directory, extension=None)` | Filenames and their sizes and UTC modification timestamps. Covers one directory level and supports a case-insensitive extension filter. |
| `search_in_file(filepath, keyword)` | Literal, case-insensitive matches with character offsets and up to 50 characters of context on either side. |
| `write_file(filepath, content)` | Success status for a UTF-8 text write. Creates parent directories and replaces an existing destination atomically. |

PDF extraction uses the embedded text layer, so image-only scans return empty text. TXT files use UTF-8. DOCX extraction covers the document body, including paragraphs and tables.
