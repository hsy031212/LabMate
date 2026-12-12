"""Run the existing local Korean STT model for the browser worker."""

import base64
import json
import sys


def main():
    sys.path.insert(0, sys.argv[1])
    import torch
    from speech.stt import WhisperSTT

    torch.set_num_threads(2)
    try:
        model = WhisperSTT("base", "cpu")
    except Exception as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), flush=True)
        return 1

    print('{"ready": true}', flush=True)
    prompt = "LabMate 실습 준비물. 젯슨 본체, 젯슨 원박스, 부품 키트, HDMI 케이블, USB 케이블. 대여, 반납."
    for line in sys.stdin.buffer:
        try:
            text = model.transcribe(base64.b64decode(line), initial_prompt=prompt)
            result = {"text": text}
        except Exception as error:
            result = {"error": str(error)}
        print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
