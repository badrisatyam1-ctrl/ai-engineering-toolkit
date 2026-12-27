# Third-party resources and licensing

The MIT license applies to the original project code, documentation, diagrams and
synthetic fixtures in this repository. No third-party model weights, datasets,
external interview notebooks, or library source distributions are vendored.

- The sentiment recipe calls Hugging Face Transformers and downloads the
  DistilBERT SST-2 checkpoint from the Hub when run. Those dependencies and
  checkpoint remain subject to their own published licenses. The optional
  root requirements.txt lists unpinned recipe dependencies; it is not a
  reproducible lockfile or a requirement for the core lab.
- The optional local-model pilot uses independently installed llama.cpp (MIT)
  and Qwen2.5-1.5B-Instruct-GGUF (Apache-2.0). Neither server binaries nor model
  weights are included. See [pilot reproduction](reliability-lab/LOCAL_MODEL_PILOT.md).
- The README catalogs and links to external libraries, documentation, projects
  and interview notes; links do not relicense the linked material.
- Python and GitHub Actions are dependencies or tools, not part of the
  repository's original code. Their respective license terms apply.
- The replay webpage is generated from the repository's own synthetic
  reliability scenarios; the live workbench uses only local fixture execution.
- The project is developed with AI assistance. The license does not grant
  rights in any third-party content or trademarks.

If you identify material requiring an attribution or a different license,
please open an issue with the file path and source so it can be corrected.
