# VersionDesk

VersionDesk is a planned support assistant for Blender 4.2 and 4.5. It will answer questions using the relevant manual, link to the section that supports its answer, and ask for the Blender version when it matters. If the manual cannot support an answer, the assistant will say so.

## Roadmap

- [x] Initialize the Git repository and document the project.
- [ ] Build a local Python search over a few versioned manual sections.
- [ ] Add answers with citations, version clarification, and a fallback for unsupported questions.
- [ ] Create 50 labeled questions and reserve a held-out test set.
- [ ] Compare keyword, vector, and hybrid search. Document Hit@5, unsupported answers, and failure examples.
- [ ] Serve the assistant with FastAPI and a simple web interface.
- [ ] Package it with Docker and deploy a public demo without login.

## Documentation

- [Blender 4.2 manual](https://docs.blender.org/manual/en/4.2/)
- [Blender 4.5 manual](https://docs.blender.org/manual/en/4.5/)
