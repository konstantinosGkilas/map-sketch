IMAGE_NAME  := map-sketcher
CONTAINER   := map-sketcher
PORT        := 8000
SHM_SIZE    := 2g
BUILD_DIR   := app

ARCH := $(shell uname -m)
ifeq ($(ARCH),arm64)
  BASE_IMAGE := seleniarm/standalone-chromium
else ifeq ($(ARCH),aarch64)
  BASE_IMAGE := seleniarm/standalone-chromium
else
  BASE_IMAGE := selenium/standalone-chrome
endif

.PHONY: build start stop restart logs status health test clean help

build: ## Build the Docker image
	docker build --build-arg BASE_IMAGE=$(BASE_IMAGE) -t $(IMAGE_NAME) $(BUILD_DIR)

start: ## Start the container (builds first if image is missing)
	@if [ -z "$$(docker images -q $(IMAGE_NAME) 2>/dev/null)" ]; then \
		echo "Image not found, building..."; \
		$(MAKE) build; \
	fi
	docker run -d \
		--name $(CONTAINER) \
		--shm-size=$(SHM_SIZE) \
		-p $(PORT):8000 \
		$(IMAGE_NAME)
	@echo "Container '$(CONTAINER)' started on port $(PORT)"
	@echo "Waiting for service to become healthy..."
	@for i in $$(seq 1 60); do \
		if curl -sf http://localhost:$(PORT)/health > /dev/null 2>&1; then \
			echo "Service is healthy."; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	echo "Warning: service did not become healthy within 60 seconds (may still be starting)."

stop: ## Stop and remove the container
	@docker stop $(CONTAINER) 2>/dev/null || true
	@docker rm $(CONTAINER) 2>/dev/null || true
	@echo "Container '$(CONTAINER)' stopped and removed."

restart: stop start ## Restart the container

logs: ## Tail container logs
	docker logs -f $(CONTAINER)

status: ## Show container status
	@docker ps -a --filter name=^/$(CONTAINER)$$ --format "table {{.ID}}\t{{.Status}}\t{{.Ports}}"

health: ## Hit the health endpoint
	@curl -sf http://localhost:$(PORT)/health | python3 -m json.tool

test: ## Send a sample map-generation request (saves output to test_output.png)
	@echo "Sending test request (Camp Nou, Barcelona)..."
	@curl -sf -X POST http://localhost:$(PORT)/map-generation \
		-H "Content-Type: application/json" \
		-d '{"coordinates":[[41.38098,2.12228],[41.38098,2.12328],[41.38018,2.12328],[41.38018,2.12228]]}' \
		--output test_output.png \
		&& echo "Saved to test_output.png" \
		|| echo "Request failed — is the service running? (make start)"

clean: stop ## Stop container, remove image, and delete artefacts
	@docker rmi $(IMAGE_NAME) 2>/dev/null || true
	@rm -f test_output.png
	@echo "Cleanup complete."

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
