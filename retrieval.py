import argparse
import json
from functools import cached_property, partial

from search import SECTIONS_FILE, TOP_K, RankedSections, Retriever, Section, search


MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
RRF_CONSTANT = 60
METHODS = ("keyword", "vector", "hybrid")


class MiniLM:
    def __init__(self) -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
        self.model = AutoModel.from_pretrained(
            MODEL_ID, revision=MODEL_REVISION, use_safetensors=True
        ).eval()

    def encode(self, texts: list[str]):
        inputs = self.tokenizer(
            texts, padding=True, truncation=True, max_length=256, return_tensors="pt"
        )
        with self.torch.inference_mode():
            tokens = self.model(**inputs).last_hidden_state
            # Average token vectors and exclude padding from the average.
            mask = inputs["attention_mask"].unsqueeze(-1)
            pooled = (tokens * mask).sum(dim=1) / mask.sum(dim=1)
            return self.torch.nn.functional.normalize(pooled, dim=1)


class RetrievalIndex:
    def __init__(self, sections: list[Section]) -> None:
        self.sections = sections

    @cached_property
    def encoder(self) -> MiniLM:
        return MiniLM()

    @cached_property
    def section_vectors(self):
        return self.encoder.encode([f"{section['title']}\n{section['text']}" for section in self.sections])

    def vector(self, query: str, version: str) -> RankedSections:
        eligible = [i for i, section in enumerate(self.sections) if section["version"] == version]
        if not eligible:
            return []
        query_vector = self.encoder.encode([query])[0]
        # A dot product between two unit-length vectors is their cosine similarity.
        scores = (self.section_vectors[eligible] @ query_vector).tolist()
        matches = [(score, self.sections[i]) for score, i in zip(scores, eligible)]
        return sorted(matches, key=lambda match: match[0], reverse=True)[:TOP_K]

    def hybrid(self, query: str, version: str) -> RankedSections:
        fused = {}
        keyword_rank = search(self.sections, query, version)
        vector_rank = self.vector(query, version)
        for ranking in (keyword_rank, vector_rank):
            for rank, (_, section) in enumerate(ranking, start=1):
                url = section["url"]
                points = 1 / (RRF_CONSTANT + rank)
                previous, _ = fused.get(url, (0, section))
                fused[url] = (previous + points, section)
        return sorted(fused.values(), key=lambda match: match[0], reverse=True)[:TOP_K]

    def retriever(self, method: str) -> Retriever:
        return {
            "keyword": partial(search, self.sections),
            "vector": self.vector,
            "hybrid": self.hybrid,
        }[method]


def main() -> None:
    sections = json.loads(SECTIONS_FILE.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description="Inspect ranked manual sections and their scores.")
    parser.add_argument("--method", choices=METHODS, required=True)
    parser.add_argument("--version", choices=sorted({section["version"] for section in sections}),
                        required=True)
    parser.add_argument("query")
    args = parser.parse_args()

    retrieve = RetrievalIndex(sections).retriever(args.method)
    for rank, (score, section) in enumerate(retrieve(args.query, args.version), start=1):
        print(f"{rank}. {section['title']} ({score:.4f})")
        print(f"   {section['url']}")


if __name__ == "__main__":
    main()
