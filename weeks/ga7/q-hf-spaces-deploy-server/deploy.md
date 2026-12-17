# Deploy guide — q-hf-spaces-deploy-server

| Field | Value |
|-------|-------|
| Platform | Hugging Face Spaces (static; Gradio on ZeroGPU) |
| Public URL | `https://huggingface.co/spaces/<user>/<word>-app` |
| Required env | none |

1. Deploy with the numbered steps in [final.md](final.md). Code is in `src/`; replace the placeholders first.
2. Test the public URL from a private window before pressing Check.
3. Keep it running until the GA closes: Save re-checks the live URL.

## Teardown (after grading)

```bash
# Space → Settings → Delete this Space
```
