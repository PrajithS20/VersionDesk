# VersionDesk

VersionDesk is a planned support assistant for Blender 4.2 and 4.5. It will answer questions using the relevant manual, link to the section that supports its answer, and ask for the Blender version when it matters. If the manual cannot support an answer, the assistant will say so.

## Roadmap

- [x] Initialize the Git repository and document the project.
- [x] Build a local Python search over a few versioned manual sections.
- [ ] Add answers with citations, version clarification, and a fallback for unsupported questions.
- [ ] Create 50 labeled questions and reserve a held-out test set.
- [ ] Compare keyword, vector, and hybrid search. Document Hit@5, unsupported answers, and failure examples.
- [ ] Serve the assistant with FastAPI and a simple web interface.
- [ ] Package it with Docker and deploy a public demo without login.

## Run the keyword search

From the project folder, run these commands with Python 3.10 or later. The search uses Python's standard library and runs offline.

```powershell
python search.py --version 4.2 "HDR"
python search.py --version 4.5 "HDR"
python search.py --version 4.5 "accurate prefilter"
python search.py --version 4.5 "teleportation"
```

The first two commands find HDR under Properties in 4.2 and Inputs in 4.5. The third finds the Prefilter settings. The fourth has no keyword matches.

[data/sections.json](data/sections.json) contains four hand-written summaries of Blender's Denoise Node documentation. Each record stores a version, section title, searchable text, and source URL. The URL fragment (such as `#inputs`) points to a heading on the manual page.

[search.py](search.py) filters by version, converts the query and each eligible section to sets of lowercase words, then scores a section by the number of shared words. It displays up to five matches in descending score order. The score measures word overlap. A passage can score well and still fail to support an answer.

## Documentation

- [Blender 4.2 manual](https://docs.blender.org/manual/en/4.2/)
- [Blender 4.5 manual](https://docs.blender.org/manual/en/4.5/)
