"""
Shared configuration module for NBD-AI project.
Reads all configuration from environment variables to work across different containers.
"""

import os
from pathlib import Path

# Embedding configuration
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "ollama")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "bona/bge-m3-korean:latest")
EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "http://ollama:11434")

# Vector DB configuration
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "200"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "20"))
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.5"))

# Directory paths (relative to container working directory)
# In containers, both api and document_generator mount resource at /app/resource
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", "resource/chroma_db"))
DOCS_DIR = Path(os.getenv("DOCS_DIR", "resource/docs"))

# LLM configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:14b")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.6"))
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://ollama:11434")
