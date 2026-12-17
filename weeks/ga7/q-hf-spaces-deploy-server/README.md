# q-hf-spaces-deploy-server

| Field     | Value |
|-----------|-------|
| Section   | weeks/ga7 |
| Marks     | 1 |
| Status    | solved |
| Deploy?   | yes |
| Started   | |
| Closed    | 2026-12-17 |

## Question

**Deploy a static and a Gradio Space on Hugging Face (1 mark)** — summarised, with your own values shown as placeholders.

Two public Spaces whose names contain your assigned word. Static: exactly one `<meta name="tds-code">` tag with your code. Gradio: an API endpoint named `calc` that takes text such as `4,9,15,2` and returns JSON with your code and your operation (here `sum`, rounded down). Each check sends 5 new lists, and the Gradio Space must be awake.

## Inputs / given data

Assigned values are seeded per email (`ROLL_NUMBER@ds.study.iitm.ac.in`) and shown on the exam page.

## Final answer

```
https://huggingface.co/spaces/<user>/<word>-site
https://huggingface.co/spaces/<user>/<word>-app
```

## Files

- [prompts.md](prompts.md) — prompt log
- [approaches.md](approaches.md) — approaches considered, chosen one and why
- [final.md](final.md) — teammate how-to and reproduction steps
- [deploy.md](deploy.md) — commands + guide to deploy
