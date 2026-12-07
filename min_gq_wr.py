import argparse
import json
import os
from dotenv import load_dotenv
from urllib.error import URLError
from urllib.request import Request, urlopen

LOCAL_MODEL_PATH = "/mnt/abi-ai/gguf-model/gemma-4-E2B-it-Q4_0.gguf"
DEFAULT_LOCAL_URL = "http://127.0.0.1:8080"
SYSTEM_PROMPT = "You are a secretary to a departmental meeting. Your task is to write a discussion\
                    notes that highlighting important discussions, facts and decision as a list\
                    Tabulate facts and figure where necessary."


def validate_local_server(base_url):
    health_url = f"{base_url.rstrip('/')}/health"
    try:
        with urlopen(health_url, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError(f"Local LLM server health check failed: HTTP {response.status}")
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Local LLM server is not available at {health_url}: {exc}") from exc
    print(f"Local LLM server is running at {base_url}")


def generate_local(user_content, base_url):
    payload = {
        "model": LOCAL_MODEL_PATH,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "max_tokens": 750,
    }
    request = Request(
        f"{base_url.rstrip('/')}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=3600) as response:
        result = json.loads(response.read().decode("utf-8"))
    return result["choices"][0]["message"]["content"]

def read_from_file(file_path):
    try:
        with open(file_path, 'r') as file:
            content = file.read()
            return content
    except FileNotFoundError:
        print(f"File not found: {file_path}")
        return None

def write_to_file(file_path, content):
    try:
        with open(file_path, 'w') as file:
            file.write(content)
    except Exception as e:
        print(f"Error writing to file: {file_path} - {str(e)}")

def process_file(input_file_path, backend="local", local_url=DEFAULT_LOCAL_URL, client=None):
    user_content = read_from_file(input_file_path)
    if user_content is not None:
        if backend == "local":
            return generate_local(user_content, local_url)

        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            max_tokens=750,
        )
        return completion.choices[0].message.content
    else:
        return None


def main():
    parser = argparse.ArgumentParser(description="Generate meeting notes using a local LLM or Groq.")
    parser.add_argument(
        "--backend",
        choices=("local", "groq"),
        default="local",
        help="Generation backend (default: local)",
    )
    parser.add_argument("--input-dir", default="out/", help="Directory containing cleaned transcripts")
    parser.add_argument("--output-dir", default="local/", help="Directory for generated notes")
    parser.add_argument(
        "--local-url",
        default=DEFAULT_LOCAL_URL,
        help=f"Local OpenAI-compatible LLM server base URL (default: {DEFAULT_LOCAL_URL})",
    )
    args = parser.parse_args()

    client = None
    if args.backend == "local":
        try:
            validate_local_server(args.local_url)
        except RuntimeError as exc:
            parser.error(str(exc))
    else:
        load_dotenv()
        from groq import Groq

        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

    # Remove existing files from the output directory
    for filename in os.listdir(args.output_dir):
        file_path = os.path.join(args.output_dir, filename)
        os.remove(file_path)

    for filename in os.listdir(args.input_dir):
        if filename.endswith(".txt"):
            input_file_path = os.path.join(args.input_dir, filename)
            output_file_path = os.path.join(args.output_dir, filename)

            output = process_file(input_file_path, args.backend, args.local_url, client)
            if output is not None:
                write_to_file(output_file_path, output)
                print(f"Processed file: {filename}")
            else:
                print(f"Error processing file: {filename}")

if __name__ == "__main__":
    main()