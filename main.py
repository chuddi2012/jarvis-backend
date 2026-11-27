# 3. Convert AI answer to speech using Azure
safe_answer = html.escape(answer)

ssml = f"""
<speak version="1.0"
  xmlns="http://www.w3.org/2001/10/synthesis"
  xml:lang="en-IN">
  <voice name="en-IN-ArjunNeural">
    <prosody rate="-8%" pitch="0%" volume="default">
      {safe_answer}
    </prosody>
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
    media_type="audio/wav"
)
