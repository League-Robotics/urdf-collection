# `models/` is committed, so none of this is needed just to use the collection.
# These targets are for regenerating it.

SHELL := /bin/bash
.DEFAULT_GOAL := help

.PHONY: help check list fetch build rebuild clean

help:  ## show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

check:  ## validate every model (no ROS required)
	python3 tools/urdf_check.py models/

list:  ## list the catalogued models
	@python3 -c "import sys; sys.path.insert(0,'tools'); import catalog; \
	[print(f\"  {m['slug']:<26} {m['title']}\") for m in catalog.MODELS]"

fetch:  ## re-checkout the pinned upstream sources into .sources/
	python3 tools/build_collection.py --fetch

build:  ## regenerate models/ from .sources/
	python3 tools/build_collection.py --build

rebuild:  ## fetch and regenerate everything
	python3 tools/build_collection.py --all

clean:  ## drop the upstream checkouts and mesh cache
	rm -rf .sources
