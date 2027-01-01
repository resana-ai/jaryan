# Native jobs export each web image by digest before joining the versioned index.
variable "NATIVE_BY_DIGEST" { default = "false" }

variable "TAG" { default = "dev" }
variable "REGISTRY" { default = "ghcr.io/resana-ai/jaryan" }

group "default" { targets = ["api", "web", "bot", "sources", "normalizer", "alerts"] }

target "_python" {
  dockerfile = "deploy/docker/python.Dockerfile"
  platforms  = ["linux/amd64", "linux/arm64"]
  attest     = ["type=provenance,mode=max", "type=sbom"]
}

target "_next" {
  dockerfile = "deploy/docker/next.Dockerfile"
  platforms  = ["linux/amd64", "linux/arm64"]
  attest     = ["type=provenance,mode=max", "type=sbom"]
}

target "api" {
  inherits = ["_python"]
  args     = { APP = "api" }
  tags     = ["${REGISTRY}/api:${TAG}"]
}

target "bot" {
  inherits = ["_python"]
  args     = { APP = "bot" }
  tags     = ["${REGISTRY}/bot:${TAG}"]
}

target "sources" {
  inherits = ["_python"]
  args     = { APP = "sources" }
  tags     = ["${REGISTRY}/sources:${TAG}"]
}

target "normalizer" {
  inherits = ["_python"]
  args     = { APP = "normalizer" }
  tags     = ["${REGISTRY}/normalizer:${TAG}"]
}

target "alerts" {
  inherits = ["_python"]
  args     = { APP = "alerts" }
  tags     = ["${REGISTRY}/alerts:${TAG}"]
}

target "web" {
  inherits = ["_next"]
  args     = { APP = "web" }
  tags     = NATIVE_BY_DIGEST == "true" ? [] : ["${REGISTRY}/web:${TAG}"]
}
