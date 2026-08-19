#!/usr/bin/env bash
set -e
source /opt/ros/jazzy/setup.bash
if [ -f /workspace/install/setup.bash ]; then
  source /workspace/install/setup.bash
fi
# Let Gazebo find meshes referenced as model:// by fetched descriptions.
export GZ_SIM_RESOURCE_PATH="/workspace/models:${GZ_SIM_RESOURCE_PATH:-}"
exec "$@"
