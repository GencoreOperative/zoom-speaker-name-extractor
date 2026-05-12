IMAGE := gencore/zoom-speaker-name-extractor

.PHONY: build run run-short

build:
	docker build -f docker/Dockerfile -t $(IMAGE) .

run:
	cat meeting.mp4 | docker run -i $(IMAGE)

run-short:
	cat short.mp4 | docker run -i $(IMAGE)
