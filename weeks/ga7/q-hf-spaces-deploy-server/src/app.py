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
