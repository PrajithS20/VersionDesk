# VersionDesk

VersionDesk is a version-aware support assistant for the English Blender 4.2 and 4.5 manuals. It retrieves relevant manual passages, answers with links to the exact sections, asks for the Blender version when it matters, and declines questions the retrieved documentation cannot support.

[**Live demo**](https://versiondesk-sand.vercel.app/) · No login required. The first answer after the app has been idle may take longer.

## Try it

| Question | Blender version | What to expect |
| --- | --- | --- |
| What does Clipping do in the Mirror modifier? | 4.2 | An answer citing the [Mirror modifier Options section](https://docs.blender.org/manual/en/4.2/modeling/modifiers/generate/mirror.html#options). |
| Where is HDR on the Denoise node? | Unspecified | A follow-up asking which version you use. HDR is under Properties in 4.2 and Inputs in 4.5. |
| What does the Set Mesh Normal node do? | 4.2 | The assistant says it couldn't find a supported answer for that release. |

## How it works

1. [The index builder](index_full_manual.py) reads pinned Blender documentation revisions with Sphinx. It splits the text into passages and stores each one with its version, heading, and source URL in a [compressed snapshot](data/manual.json.gz).
2. [The retrieval and answer pipeline](rag.py) searches SQLite FTS5 using BM25, stemming, and title matches. It searches the selected release or checks both when the question leaves the version open.
3. Qwen2.5-1.5B Instruct reads the retrieved passages and returns an answer, a version follow-up, or an abstention. Python resolves source IDs to URLs from the retrieved passages.
4. [FastAPI](app.py) serves the [web interface](web/) and accepts questions at `POST /ask`. The JSON response contains the action, reply text, and citations.

| Manual | Indexed pages | Passages |
| --- | ---: | ---: |
| Blender 4.2 | 1,967 | 8,512 |
| Blender 4.5 | 2,071 | 9,073 |

The index covers manual text. One shared Open Image Denoise reference supplies additional context for Albedo.

## Run locally

Use Python 3.12. These commands are for Windows PowerShell. The first model download is about 1.1 GB. Inference runs locally on CPU and requires no API key.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-rag.txt
.\.venv\Scripts\python.exe rag.py --download-model
.\.venv\Scripts\python.exe -m uvicorn app:app --reload
```

Open the [local web app](http://127.0.0.1:8000/) or the [interactive API docs](http://127.0.0.1:8000/docs).

### Run with Docker

The production image bundles the API, web assets, manual snapshot, and pinned model. Its build stage compiles the inference library for Debian. Build it in Linux container mode and run it on localhost.

```powershell
docker build --tag versiondesk:production .
docker run --rm --publish 127.0.0.1:7860:7860 versiondesk:production
```

Open the [containerized app](http://127.0.0.1:7860/). The public demo runs on Vercel Hobby. [The Vercel configuration](vercel.json) selects the Container runtime, and pushes to GitHub `main` trigger production deployments.

## Evaluation

The original benchmark has [30 development questions](evaluation/development.json) and [20 held-out questions](evaluation/held_out.json). Labels record the expected action and exact section links when an answer is supported. Versions and paraphrases of the same question are kept in the same split.

| Retrieval method | Hit@5 | Hit@1 | Unsupported answers | Expected action and exact citations |
| --- | ---: | ---: | ---: | ---: |
| Keyword | 10/10 | 9/10 | 0/6 | 19/20 |
| Vector (MiniLM and cosine similarity) | 10/10 | 10/10 | 0/6 | 19/20 |
| Hybrid (reciprocal rank fusion) | 10/10 | 9/10 | 0/6 | 19/20 |

Hit@5 and Hit@1 measure whether the expected section appears in the first five results or first result, respectively. The unsupported-answer rate measures how often the assistant attempts an answer when the expected action is to abstain. This snapshot had only two candidate sections per version, which limited what Hit@5 could reveal. The benchmark used a shared rules-based answer policy. Reproduce the reported scores from the [benchmark commit](https://github.com/PrajithS20/VersionDesk/commit/608d5c9fa5f9dc88fdd235f634a00bd6600eda94) with `requirements-retrieval.txt` and `python evaluate_retrieval.py --split held_out`.

The full-manual RAG implementation was tested separately. It passed **14 unit tests** and **11 of 11 real-model smoke cases** for expected actions and required citations. The public smoke test also checks that the page and API work without credentials.

### Failure examples

- The early answer rules missed a paraphrased question about the HDR socket and abstained where the test expected a version follow-up.
- The model initially answered a request for exact denoising time with general performance guidance. The current assistant abstains when the retrieved passages provide no duration.
- A Pack Resources answer cited the right section but described the operation too broadly. Blender packs eligible resources, so the answer text still needs judgment even when the citation is correct. [Pack Resources section](https://docs.blender.org/manual/en/4.5/files/blend/packed_data.html#pack-resources)

### Run the checks

```powershell
python validate_evaluation.py
python -m unittest -v test_rag test_manual_index
.\.venv\Scripts\python.exe evaluate_rag.py --full
python smoke_service.py https://versiondesk-sand.vercel.app
```

Use `python smoke_service.py http://127.0.0.1:7860` to test the local container.

## Rebuild the manual snapshot

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-index.txt
.\.venv\Scripts\python.exe index_full_manual.py
```

The importer downloads the pinned source revisions into the ignored `data/.manual-cache/` directory. The checked-in snapshot is enough to run the app. Restart the server after replacing the index.

## Sources and attribution

- Blender Manual contributors provide the manual text under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The indexed text retains its upstream section links. [Blender 4.2 manual](https://docs.blender.org/manual/en/4.2/) · [Blender 4.5 manual](https://docs.blender.org/manual/en/4.5/)
- The shared Open Image Denoise Albedo reference is licensed under [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). [Open Image Denoise reference](https://github.com/RenderKit/oidn/blob/v2.3.3/doc/api.md#albedos)
- The bundled model comes from [Qwen's GGUF release](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF).
