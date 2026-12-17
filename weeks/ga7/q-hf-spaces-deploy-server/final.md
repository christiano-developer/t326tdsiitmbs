# Final — q-hf-spaces-deploy-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-hf-spaces-deploy-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-hf-spaces-deploy-server)

## How to solve (for a teammate)

1. Use a Hugging Face account with a verified email that is more than 30 days old. Free accounts can host 2 ZeroGPU Spaces.
2. Open `https://huggingface.co/new-space`: name `<word>-app`, SDK **Gradio**, template **Blank**, hardware **ZeroGPU (Free)**, **Public**. Create it.
3. In **Files**, add `requirements.txt` and then `app.py` from below, with your code. For another operation, change the calculation and the JSON key.
4. Wait until the status is **Running** (about 2 minutes), then try `4,9,15,2`.
5. Create a second Space: `<word>-site`, SDK **Static**, **Public**. Replace its `index.html` with the page below.
6. Open the Gradio Space so it is awake, paste both Space page links (one per line), **Check**, then **Save**.

`requirements.txt`:

```text
spaces
torch==2.11.0
```

`app.py`:

```python
import math

import spaces  # must be imported before torch on ZeroGPU
import gradio as gr
import torch

CODE = "TDSH-XXXXXX"  # your code from the exam page


@spaces.GPU(duration=5)
def gpu_sum(values: list[float]) -> float:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return torch.tensor(values, dtype=torch.float64, device=device).sum().item()


def calc(nums: str) -> dict:
    values = [float(x) for x in nums.split(",") if x.strip()]
    try:
        total = gpu_sum(values)
    except Exception as exc:  # no GPU free, or the caller's quota is used up
        print(f"GPU unavailable, using CPU: {exc!r}", flush=True)
        total = math.fsum(values)
    # round first so float noise (e.g. 2.9999999999) does not floor wrongly
    return {"code": CODE, "sum": math.floor(round(total, 9))}


gr.Interface(fn=calc, inputs="text", outputs="json", api_name="calc").launch()
```

`index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="tds-code" content="TDSH-XXXXXX">
    <title>My Space</title>
  </head>
  <body>
    <h1>Hello from Hugging Face Spaces</h1>
  </body>
</html>
```

## Final prompt

```text
Build a Gradio app for a free Hugging Face ZeroGPU Space: endpoint calc, input "4,9,15,2", output {"code":"<CODE>","<op>":<whole number, floored>}. Compute in a @spaces.GPU(duration=5) torch function and fall back to the CPU on any GPU or quota error.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
# from any terminal, once the Space is Running
ID=$(curl -s -X POST https://<user>-<word>-app.hf.space/gradio_api/call/calc \
  -H 'Content-Type: application/json' -d '{"data":["4,9,15,2"]}' | jq -r .event_id)
curl -sN https://<user>-<word>-app.hf.space/gradio_api/call/calc/$ID
```

## Expected output

```
event: complete
data: [{"code": "TDSH-XXXXXX", "sum": 30}]
```

## Answer submitted

```
https://huggingface.co/spaces/<user>/<word>-site
https://huggingface.co/spaces/<user>/<word>-app
```
