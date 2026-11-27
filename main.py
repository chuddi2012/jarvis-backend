
import os
import html
import requests

from fastapi import FastAPI, UploadFile, File, Header, HTTPException
from fastapi.responses import Response

app = FastAPI(title="JARVIS Backend")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

SPEECH_KEY = os.getenv("SPEECH_KEY")
SPEECH_REGION = os.getenv("SPEECH_REGION")
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN")

MAX_AUDIO_SIZE = 2 * 1024 * 1024  # 2 MB


@app.get("/")
def home():
    return {"status": "JARVIS backend is running"}


@app.post("/ask")
async def ask(
    audio: UploadFile = File(...),
    x_device_token: str = Header(default="")
):
    if not DEVICE_TOKEN or x_device_token != DEVICE_TOKEN:
        raise HTTPException(401, "Invalid device token")

    if not GROQ_API_KEY or not SPEECH_KEY or not SPEECH_REGION:
        raise HTTPException(500, "Backend configuration is incomplete")

    audio_data = await audio.read()

    if len(audio_data) > MAX_AUDIO_SIZE:
        raise HTTPException(413, "Audio file is too large")

    if not audio_data.startswith(b"RIFF") or audio_data[8:12] != b"WAVE":
        raise HTTPException(400, "Please send a WAV audio file")

    try:
        # 1. Convert voice to text using Azure Speech
        stt_url = (
            f"https://{SPEECH_REGION}.stt.speech.microsoft.com/"
            "speech/recognition/conversation/cognitiveservices/v1"
        )

        stt_response = requests.post(
            stt_url,
            params={"language": "en-IN", "format": "simple"},
            headers={
                "Ocp-Apim-Subscription-Key": SPEECH_KEY,
                "Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000"
            },
            data=audio_data,
            timeout=45
        )
        stt_response.raise_for_status()

        transcript = stt_response.json().get("DisplayText", "").strip()

        if not transcript:
            raise HTTPException(400, "I couldn't understand the audio")

        # 2. Ask Groq AI
        groq_response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": GROQ_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are JARVIS, a helpful desktop voice assistant. "
                            "Answer naturally and clearly. Keep spoken answers "
                            "short unless the user asks for detail."
                        )
                    },
                    {"role": "user", "content": transcript}
                ],
                "temperature": 0.6,
                "max_completion_tokens": 250
            },
            timeout=60
        )
        groq_response.raise_for_status()

        answer = (
            groq_response.json()["choices"][0]["message"]["content"].strip()
        )

        # 3. Convert AI answer to speech using Azure
        safe_answer = html.escape(answer)

        ssml = f"""
        <speak version="1.0"
          xmlns="http://www.w3.org/2001/10/synthesis"
          xml:lang="en-IN">
          <voice name="en-IN-PrabhatNeural">
            {safe_answer}
          </voice>
        </speak>
        """

        tts_url = (
            f"https://{SPEECH_REGION}.tts.speech.microsoft.com/"
            "cognitiveservices/v1"
        )

        tts_response = requests.post(
            tts_url,
            headers={
                "Ocp-Apim-Subscription-Key": SPEECH_KEY,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "riff-16khz-16bit-mono-pcm"
            },
            data=ssml.encode("utf-8"),
            timeout=60
        )
        tts_response.raise_for_status()

        return Response(
            content=tts_response.content,
            media_type="audio/wav",
            headers={
                "X-Transcript": transcript[:500],
                "X-Answer": answer[:1000]
            }
        )

    except requests.RequestException:
        raise HTTPException(
            502, "A speech or AI service could not be reached"
        )
