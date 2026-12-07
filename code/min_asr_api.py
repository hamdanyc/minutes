import argparse
import json
import mimetypes
import os
import uuid
from urllib.error import URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

LOCAL_MODEL_PATH = "/mnt/abi-ai/gguf-model/Qwen3-ASR-1.7B-BF16.gguf"
DEFAULT_LOCAL_URL = "http://127.0.0.1:9931"


def validate_local_server(base_url):
    health_url = f"{base_url.rstrip('/')}/health"
    try:
        with urlopen(health_url, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError(f"Local ASR server health check failed: HTTP {response.status}")
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(
            f"Local ASR server is not available at {health_url}: {exc}"
        ) from exc
    print(f"Local ASR server is running at {base_url}")


def transcribe_local(file, filename, base_url):
    boundary = uuid.uuid4().hex
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    escaped_filename = os.path.basename(filename).replace('"', "")
    fields = {
        "model": LOCAL_MODEL_PATH,
        "language": "ms",
        "temperature": "0.0",
    }

    body = bytearray()
    for name, value in fields.items():
        body.extend(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{value}\r\n".encode("utf-8")
        )
    body.extend(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{escaped_filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
    )
    body.extend(file.read())
    body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

    request = Request(
        f"{base_url.rstrip('/')}/v1/audio/transcriptions",
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urlopen(request, timeout=3600) as response:
        result = json.loads(response.read().decode("utf-8"))
    return result["text"]


def transcribe_audio(input_dir, output_dir, backend="local", local_url=DEFAULT_LOCAL_URL):
    if backend == "local":
        validate_local_server(local_url)
    else:
        load_dotenv()
        from groq import Groq

        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

    # Clean up the output directory
    for output_file in os.listdir(output_dir):
        os.remove(os.path.join(output_dir, output_file))

    # Loop through all files in the input directory
    for filename in os.listdir(input_dir):
        if filename.endswith((".mp3", ".wav")):
            try:
                with open(os.path.join(input_dir, filename), "rb") as file:
                    if backend == "local":
                        text = transcribe_local(file, filename, local_url)
                    else:
                        transcription = client.audio.transcriptions.create(
                            file=file,
                            model="whisper-large-v3-turbo",
                            language="ms",
                            temperature=0.0,
                        )
                        text = transcription.text

                with open(os.path.join(output_dir, f"{filename}.txt"), "w", encoding="utf-8") as output_file:
                    output_file.write(text)
                print(f"Process file {filename} ...done")
            except Exception as exc:
                print(f"Error processing file {filename}: {exc}")


def main():
    parser = argparse.ArgumentParser(description="Transcribe audio using a local ASR server or Groq.")
    parser.add_argument(
        "--backend",
        choices=("local", "groq"),
        default="local",
        help="Transcription backend (default: local)",
    )
    parser.add_argument("--input-dir", default="audio/", help="Directory containing audio files")
    parser.add_argument("--output-dir", default="script/", help="Directory for transcript files")
    parser.add_argument(
        "--local-url",
        default=DEFAULT_LOCAL_URL,
        help=f"Local OpenAI-compatible ASR server base URL (default: {DEFAULT_LOCAL_URL})",
    )
    args = parser.parse_args()

    try:
        transcribe_audio(args.input_dir, args.output_dir, args.backend, args.local_url)
    except RuntimeError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
