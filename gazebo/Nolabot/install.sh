#!/bin/bash
# Install Nolabot onto a Gazebo sim host (buzzkill).
#
# Everything lands under /opt/gazebo, which roles/gazebo creates group-writable
# by `ros` and puts on GZ_SIM_RESOURCE_PATH. Models go in a `derived/`
# subdirectory: the profile script adds any subdirectory that is NOT itself a
# model to the resource path, so model://romi_tank resolves without touching the
# curated collection in models/1-drives.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
GZ=/opt/gazebo

echo "== directories =="
sudo mkdir -p "$GZ"/{worlds,media/textures,models/derived}
sudo chown -R root:ros "$GZ"/media "$GZ"/models/derived
sudo chmod -R g+w "$GZ"/media "$GZ"/models/derived

echo "== textures and heightmaps =="
sudo install -o root -g ros -m 0664 "$HERE"/media/textures/* "$GZ"/media/textures/

echo "== tank models =="
for m in romi_tank romi_tank_red; do
  sudo rm -rf "$GZ/models/derived/$m"
  sudo cp -r "$HERE/models/$m" "$GZ/models/derived/$m"
done
sudo chown -R root:ros "$GZ"/models/derived
sudo chmod -R g+w "$GZ"/models/derived

echo "== world =="
sudo install -o root -g ros -m 0664 "$HERE"/worlds/fleet_romi.sdf "$GZ"/worlds/

echo "== runtime nodes and launcher =="
sudo install -o root -g ros -m 0664 "$HERE"/nodes/sim_boost.py "$GZ"/sim_boost.py
sudo install -o root -g ros -m 0664 "$HERE"/nodes/enemy_ai.py "$GZ"/enemy_ai.py
sudo install -o root -g ros -m 0775 "$HERE"/sim-up "$GZ"/sim-up

echo
echo "installed. start it with:"
echo "  /opt/gazebo/sim-up /opt/gazebo/worlds/fleet_romi.sdf romi_tank diff"
