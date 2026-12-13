"""Run the existing local Korean STT model for the browser worker."""

import base64
import json
import sys


def prime_cuda_decoder(stt, torch):
    from whisper import DecodingOptions, decode
    from whisper.audio import N_FRAMES

    model = stt._model
    mel = torch.zeros((model.dims.n_mels, N_FRAMES), device="cuda")
    with torch.inference_mode():
        decode(model, mel, DecodingOptions(language="ko", sample_len=1))
    torch.cuda.synchronize()


def main():
    sys.path.insert(0, sys.argv[1])
    import torch
    from speech import SpeechError
    from speech.stt import WhisperSTT

    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    try:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        try:
            model = WhisperSTT("base", device)
        except SpeechError:
            if device != "cuda":
                raise
            torch.cuda.empty_cache()
            model = WhisperSTT("base", "cpu")
    except Exception as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), flush=True)
        return 1

    if model.device == "cuda":
        try:
            prime_cuda_decoder(model, torch)
        except (RuntimeError, ValueError) as error:
            print(f"Whisper GPU 예열 오류: {error}", file=sys.stderr, flush=True)

    print(json.dumps({"ready": True, "device": model.device}), flush=True)
    prompts = {
        "request": "LabMate 실습 준비물. 젯슨 본체, 젯슨 원박스, 부품 키트, HDMI 케이블, USB 케이블. 대여, 반납.",
        "identity": "LabMate 실습 대여자 확인. 조 번호, 학번 숫자, 이름.",
    }
    for line in sys.stdin.buffer:
        try:
            packet = json.loads(line) if line.startswith(b"{") else {"purpose": "request", "audio": line}
            text = model.transcribe(base64.b64decode(packet["audio"]), initial_prompt=prompts[packet["purpose"]])
            result = {"text": text}
        except Exception as error:
            result = {"error": str(error)}
        print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
