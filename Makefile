SCRIPT := glean-chat
TARGET_NAME := glean-chat
BIN_DIR ?= $(HOME)/.local/bin
TARGET := $(BIN_DIR)/$(TARGET_NAME)
SOURCE := $(abspath $(SCRIPT))

MCP_SCRIPT := glean_mcp_server.py
MCP_SOURCE := $(abspath $(MCP_SCRIPT))
PYTHON ?= python3

DOCKER ?= docker
IMAGE_NAME ?= glean-mcp
IMAGE_TAG ?= latest
IMAGE := $(IMAGE_NAME):$(IMAGE_TAG)

.PHONY: install uninstall reinstall where help \
        deps mcp-run mcp-config-local \
        docker-build docker-rebuild docker-run mcp-config

install:
	mkdir -p "$(BIN_DIR)"
	chmod +x "$(SCRIPT)"
	ln -sfn "$(SOURCE)" "$(TARGET)"
	@echo "Installed $(TARGET_NAME) -> $(SOURCE)"
	@echo "Ensure $(BIN_DIR) is on your PATH."

uninstall:
	rm -f "$(TARGET)"
	@echo "Removed $(TARGET)"

reinstall: uninstall install

where:
	@echo "$(TARGET) -> $(SOURCE)"

# ---------- Local-Python MCP server (no Docker required) ----------

deps:
	$(PYTHON) -m pip install -r requirements.txt

mcp-run:
	$(PYTHON) "$(MCP_SOURCE)"

mcp-config-local:
	@echo 'Add the following to ~/.cursor/mcp.json under "mcpServers":'
	@echo ''
	@echo '"glean-chat": {'
	@echo '  "command": "$(PYTHON)",'
	@echo '  "args": ["$(MCP_SOURCE)"],'
	@echo '  "env": {'
	@echo '    "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE": "YOUR_COOKIE_VALUE",'
	@echo '    "GLEAN_BACKEND_HOST": "YOUR_BACKEND_HOST"'
	@echo '  }'
	@echo '}'

# ---------- Dockerized MCP server (recommended, no host deps) ----------

docker-build:
	$(DOCKER) build -t $(IMAGE) .

docker-rebuild:
	$(DOCKER) build --no-cache -t $(IMAGE) .

# Quick local sanity check: pipe an empty line in so the server starts its
# stdio loop, complains about the non-JSON, and exits cleanly. If you see
# a Pydantic "Invalid JSON" message and exit 0, the container is healthy.
docker-run:
	@echo '' | $(DOCKER) run -i --rm \
	  -e OKTA_SAML_HOSTED_LOGIN_SESSION_STORE \
	  -e GLEAN_BACKEND_HOST \
	  -e GLEAN_DEFAULT_MODE \
	  -e GLEAN_REQUEST_TIMEOUT \
	  -e GLEAN_MCP_LOG_LEVEL \
	  $(IMAGE); echo "exit=$$?"

mcp-config:
	@echo 'Add the following to ~/.cursor/mcp.json under "mcpServers":'
	@echo ''
	@echo '"glean-chat": {'
	@echo '  "command": "$(DOCKER)",'
	@echo '  "args": ['
	@echo '    "run", "-i", "--rm",'
	@echo '    "-e", "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE",'
	@echo '    "-e", "GLEAN_BACKEND_HOST",'
	@echo '    "$(IMAGE)"'
	@echo '  ],'
	@echo '  "env": {'
	@echo '    "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE": "YOUR_COOKIE_VALUE",'
	@echo '    "GLEAN_BACKEND_HOST": "YOUR_BACKEND_HOST"'
	@echo '  }'
	@echo '}'

help:
	@echo "CLI targets:"
	@echo "  make install            # Symlink CLI into \$$HOME/.local/bin"
	@echo "  make uninstall          # Remove CLI symlink"
	@echo "  make reinstall          # Recreate CLI symlink"
	@echo "  make where              # Show CLI source and target paths"
	@echo ""
	@echo "MCP server (recommended: Docker, no host deps):"
	@echo "  make docker-build       # Build the $(IMAGE) image"
	@echo "  make docker-rebuild     # Rebuild without using the layer cache"
	@echo "  make docker-run         # Smoke-test the container (stdio)"
	@echo "  make mcp-config         # Print an mcp.json snippet (Docker)"
	@echo ""
	@echo "MCP server (local Python interpreter):"
	@echo "  make deps               # pip install -r requirements.txt"
	@echo "  make mcp-run            # Run the server with $(PYTHON) (debug)"
	@echo "  make mcp-config-local   # Print an mcp.json snippet (local Python)"
	@echo ""
	@echo "Overridable variables:"
	@echo "  BIN_DIR=\$$HOME/bin       PYTHON=\$$(which python3.12)"
	@echo "  DOCKER=podman           IMAGE_NAME=glean-mcp   IMAGE_TAG=latest"
