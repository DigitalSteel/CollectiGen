from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from .automation_templates import concrete_sdxl_tags
from .dataset_manager import DatasetManager
from .image_record import ImageRecord
from .tag_collection import normalize_tag
from .typed_boundary import IMAGE_CONTEXT_SOURCE_PREFIX

@dataclass
class QuerySpec:
    present: list[str]
    missing: list[str]
    require_all: list[str]
    ignore_any: list[str]

class DatasetQueryEngine:
    def __init__(self, dataset: DatasetManager, knowledge=None):
        self.dataset = dataset
        self.knowledge = knowledge if knowledge is not None else getattr(dataset,"knowledge",None)

    def _key(self,value: str) -> str:
        record=self.knowledge.find(value) if self.knowledge is not None else None
        return normalize_tag(record.display if record is not None else value)

    def search(self, *, present: Iterable[str]=(), missing: Iterable[str]=(),
               require_all: Iterable[str]=(), ignore_any: Iterable[str]=()) -> list[Path]:
        p={self._key(x) for x in present if self._key(x)}
        m={self._key(x) for x in missing if self._key(x)}
        r={self._key(x) for x in require_all if self._key(x)}
        i={self._key(x) for x in ignore_any if self._key(x)}
        out=[]
        cached = self.dataset.index.records_by_path() if self.dataset.index else {}
        for image in self.dataset.images:
            record = cached.get(image)
            try:
                values = concrete_sdxl_tags(
                    record.tags if record is not None else ImageRecord(image).annotation.all_structured_tags()
                )
                tags={self._key(x) for x in values}
            except Exception:
                continue
            if p and not p.issubset(tags): continue
            if m and any(x in tags for x in m): continue
            if r and not r.issubset(tags): continue
            if i and any(x in tags for x in i): continue
            out.append(image)
        return out

    def conflicts(self, groups: Iterable[Iterable[str]]) -> list[tuple[Path,list[str]]]:
        result=[]
        normalized=[[self._key(x) for x in group if self._key(x)] for group in groups]
        cached = self.dataset.index.records_by_path() if self.dataset.index else {}
        for image in self.dataset.images:
            record = cached.get(image)
            try:
                if record is None:
                    annotation=ImageRecord(image).annotation
                    scopes=[
                        annotation.all_structured_tags(include_contexts=False),
                        *(context.all_tags() for context in annotation.contexts),
                    ]
                else:
                    context_scopes: dict[str,list[str]]={}
                    main=[]
                    for value in record.tags:
                        context_ids=[
                            source[len(IMAGE_CONTEXT_SOURCE_PREFIX):]
                            for source in record.tag_sources.get(value,())
                            if source.startswith(IMAGE_CONTEXT_SOURCE_PREFIX)
                        ]
                        if context_ids:
                            for context_id in context_ids:
                                context_scopes.setdefault(context_id,[]).append(value)
                        else:
                            main.append(value)
                    scopes=[main,*context_scopes.values()]
            except Exception: continue
            for group in normalized:
                for values in scopes:
                    tags={
                        self._key(x) for x in concrete_sdxl_tags(values)
                    }
                    found=[x for x in group if x in tags]
                    if len(found)>1:
                        result.append((image,found)); break
                else:
                    continue
                break
        return result
