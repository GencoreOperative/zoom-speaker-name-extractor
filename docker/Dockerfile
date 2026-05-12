FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only torch — avoids the ~2GB CUDA build pulled in by default
RUN pip install --no-cache-dir \
    torch==2.3.1+cpu \
    torchvision==0.18.1+cpu \
    -f https://download.pytorch.org/whl/cpu/torch_stable.html

# Install easyocr without letting pip pull in a CUDA torch over the top
RUN pip install --no-cache-dir easyocr==1.7.2 --no-deps

# Remaining easyocr runtime dependencies (no torch/torchvision — already installed)
RUN pip install --no-cache-dir \
    opencv-python-headless \
    scipy \
    "numpy>=2.0" \
    Pillow \
    scikit-image \
    python-bidi \
    PyYAML \
    Shapely \
    pyclipper \
    ninja \
    pytest

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download the EasyOCR English model so the container works offline
RUN python3 -c "import easyocr; easyocr.Reader(['en'], gpu=False, verbose=False)"

COPY common.py .
COPY 1-extract-frames.sh .
COPY 2-detect-corner.py .
COPY 3-ocr-frames.py .
COPY 4-format-output.py .
COPY pytest.ini .
RUN chmod +x 1-extract-frames.sh
COPY tests/ tests/

# Run tests during build — a failing test aborts the image build.
RUN python3 -m pytest tests/ -v

COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
