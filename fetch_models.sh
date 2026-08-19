#!/usr/bin/env bash
#
# Fetch the upstream robot descriptions catalogued in README.md.
#
# Each entry is pinned to a specific commit and sparse-checked-out so you only
# get the description package, not the whole robot stack. Upstream LICENSE
# files come along with each one.
#
#   ./fetch_models.sh              # everything (~180 MB, mostly meshes)
#   ./fetch_models.sh --light      # only the mesh-free models (~1 MB)
#   ./fetch_models.sh sam_bot diffbot frc_swerve_roboeagles
#   ./fetch_models.sh --list
#
# Re-running is safe: an existing model directory is left alone unless you
# pass --force.

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$HERE/models"

# name | repo | commit | sparse path | approx MB | tag
ENTRIES=(
  "sam_bot|https://github.com/ros-navigation/navigation2_tutorials|050a2d6e8bb82e0ff7baa92f41d77be9d79ebcb8|sam_bot_description|0.1|light"
  "diffbot|https://github.com/ros-controls/ros2_control_demos|0d9df42ab19bc3f8f53b04f8d43ae7ae9857cd64|example_2|0.2|light"
  "articubot_one|https://github.com/joshnewans/articubot_one|cd1eb0f503012a65552fd088cdbd9cf8ac133cbc|description|0.1|light"
  "frc_uwreact|https://github.com/uwreact/uwreact_robot|14faefad36cbc166761515fdcc837d0ec1a536fb|uwreact_description|0.1|light"
  "linorobot2|https://github.com/linorobot/linorobot2|90cc23b37a4154c71e5b97924013d6f8c076722c|linorobot2_description|7|heavy"
  "rosbot|https://github.com/husarion/rosbot_ros|7c7bfa449011905be63442b6c0ca98b35131cabc|rosbot_description|9|heavy"
  "andino|https://github.com/Ekumen-OS/andino|3da85f75fc0a262fe2c78188270d8799a601c9cf|andino_description|12|heavy"
  "turtlebot4|https://github.com/turtlebot/turtlebot4|7fd29fb420e906f3aca4a904adb54b69b11c7c00|turtlebot4_description|29|heavy"
  "turtlebot3|https://github.com/ROBOTIS-GIT/turtlebot3|fc817ce3073af1d6032397c64504134882af5e9a|turtlebot3_description|40|heavy"
  "romi_ros1|https://github.com/charlie51135/robot-sim|b52f5fe7f193f85444d62263cbbebc7924251e4f|my_robot|17|heavy"
  "frc_swerve_roboeagles|https://github.com/RoboEagles4828/ros2-swerve-controller|d2d99da7c9921533a793e40645c4667e0c0262f2|src/swerve_description|29|heavy"
  "frc_varveropoulos|https://github.com/LeonidasVarveropoulos/robot-frc|b6fb64ef2c6e6a05f97b2f2ac73fa93bd74833c3|src/robot_urdf|23|heavy"
  "ftcsim|https://github.com/osrf/ftcsim|f2fcefee098cf1054e4ea05f70a823b4672f8c69|models|31|heavy"
)

FORCE=0
LIGHT_ONLY=0
WANTED=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --force) FORCE=1 ;;
    --light) LIGHT_ONLY=1 ;;
    --list)
      printf "%-24s %6s  %s\n" NAME MB REPO
      for e in "${ENTRIES[@]}"; do
        IFS='|' read -r n r c p mb t <<< "$e"
        printf "%-24s %6s  %s\n" "$n" "$mb" "$r"
      done
      exit 0 ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \?//'; exit 0 ;;
    -*) echo "unknown flag: $1" >&2; exit 2 ;;
    *) WANTED+=("$1") ;;
  esac
  shift
done

command -v git >/dev/null || { echo "git is required" >&2; exit 1; }

fetch_one() {
  local name="$1" repo="$2" commit="$3" path="$4"
  local target="$DEST/$name"

  if [[ -d "$target" && $FORCE -eq 0 ]]; then
    echo "  skip   $name (already present; --force to refetch)"
    return 0
  fi
  rm -rf "$target"

  local work
  work="$(mktemp -d)"
  (
    cd "$work" || exit 1
    git init -q .
    git remote add origin "$repo"
    git config core.sparseCheckout true
    git sparse-checkout set --no-cone "/$path" "/LICENSE*" "/COPYING*" >/dev/null 2>&1 \
      || printf '%s\nLICENSE*\nCOPYING*\n' "$path" > .git/info/sparse-checkout
    # GitHub allows fetching an arbitrary commit by SHA.
    git fetch -q --depth 1 origin "$commit" || exit 1
    git checkout -q FETCH_HEAD || exit 1
  )
  local rc=$?

  if [[ $rc -ne 0 || ! -d "$work/$path" ]]; then
    echo "  FAIL   $name (fetch or sparse checkout failed)"
    rm -rf "$work"
    return 1
  fi

  mkdir -p "$target"
  cp -r "$work/$path" "$target/"
  for l in "$work"/LICENSE* "$work"/COPYING*; do
    [[ -e "$l" ]] && cp "$l" "$target/" 2>/dev/null
  done
  cat > "$target/UPSTREAM.txt" <<EOF
source:  $repo
commit:  $commit
path:    $path
fetched: $(date -u +%Y-%m-%dT%H:%M:%SZ)

This directory is an unmodified sparse checkout of the upstream repository.
Upstream copyright and license apply; see the LICENSE file here if one was
present at the repository root, otherwise check the upstream repo.
EOF
  rm -rf "$work"
  local sz
  sz=$(du -sh "$target" | cut -f1)
  echo "  ok     $name ($sz)"
  return 0
}

mkdir -p "$DEST"
failed=0
count=0

for e in "${ENTRIES[@]}"; do
  IFS='|' read -r name repo commit path mb tag <<< "$e"

  if [[ ${#WANTED[@]} -gt 0 ]]; then
    match=0
    for w in "${WANTED[@]}"; do [[ "$w" == "$name" ]] && match=1; done
    [[ $match -eq 1 ]] || continue
  elif [[ $LIGHT_ONLY -eq 1 && "$tag" != "light" ]]; then
    continue
  fi

  count=$((count + 1))
  fetch_one "$name" "$repo" "$commit" "$path" || failed=$((failed + 1))
done

echo
if [[ $count -eq 0 ]]; then
  echo "nothing matched; try --list"
  exit 2
fi
echo "$((count - failed))/$count fetched into $DEST"
[[ $failed -gt 0 ]] && echo "$failed failed" && exit 1

echo
echo "Next: python3 tools/urdf_check.py models/"
exit 0
