# Thin wrappers. Everything here works outside Docker too if you have ROS 2
# Jazzy sourced; the docker/ targets are for when you do not.

SHELL := /bin/bash
.DEFAULT_GOAL := help

.PHONY: help check fetch fetch-light build display gz clean docker-build docker-shell

help:  ## show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

check:  ## validate every description (no ROS required)
	python3 tools/urdf_check.py models/

fetch:  ## fetch all upstream descriptions (~180 MB)
	./fetch_models.sh

fetch-light:  ## fetch only the mesh-free descriptions (~0.5 MB)
	./fetch_models.sh --light

build:  ## colcon build the packages under models/
	colcon build --base-paths models --symlink-install

display:  ## RViz only, no physics
	ros2 launch romi_description display.launch.py

gz:  ## Gazebo Sim + bridge
	ros2 launch romi_description gz.launch.py

clean:  ## remove colcon artifacts and fetched models
	rm -rf build install log
	find models -mindepth 1 -maxdepth 1 -not -name romi_description -exec rm -rf {} +

docker-build:  ## build the ROS 2 Jazzy image
	UID=$$(id -u) GID=$$(id -g) docker compose -f docker/compose.yaml build

docker-shell:  ## shell into the container with this repo mounted
	UID=$$(id -u) GID=$$(id -g) docker compose -f docker/compose.yaml run --rm dev
