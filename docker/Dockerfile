# ROS 2 Jazzy + Gazebo Harmonic, enough to actually run the descriptions.
#
# Build:  docker compose -f docker/compose.yaml build
# Run:    docker compose -f docker/compose.yaml run --rm dev
#
# GUI (Gazebo, RViz) goes to the host X server; see compose.yaml.

FROM ros:jazzy-ros-base

ARG DEBIAN_FRONTEND=noninteractive
ARG USERNAME=dev
ARG UID=1000
ARG GID=1000

RUN apt-get update && apt-get install -y --no-install-recommends \
      # simulator
      ros-jazzy-ros-gz \
      ros-jazzy-ros-gz-sim \
      ros-jazzy-ros-gz-bridge \
      # control stack, for romi_ros2_control.urdf
      ros-jazzy-gz-ros2-control \
      ros-jazzy-ros2-control \
      ros-jazzy-ros2-controllers \
      ros-jazzy-diff-drive-controller \
      ros-jazzy-joint-state-broadcaster \
      # description + visualisation
      ros-jazzy-xacro \
      ros-jazzy-robot-state-publisher \
      ros-jazzy-joint-state-publisher-gui \
      ros-jazzy-rviz2 \
      ros-jazzy-urdf-tutorial \
      # driving it around
      ros-jazzy-teleop-twist-keyboard \
      ros-jazzy-twist-mux \
      # build + convenience
      python3-colcon-common-extensions \
      python3-rosdep \
      git curl less nano \
    && rm -rf /var/lib/apt/lists/*

# Non-root user matching the host so files written into the mounted workspace
# do not come back owned by root.
RUN if getent group ${GID} >/dev/null; then \
        groupmod -n ${USERNAME} "$(getent group ${GID} | cut -d: -f1)"; \
    else \
        groupadd -g ${GID} ${USERNAME}; \
    fi \
 && if getent passwd ${UID} >/dev/null; then \
        usermod -l ${USERNAME} -d /home/${USERNAME} -m "$(getent passwd ${UID} | cut -d: -f1)"; \
    else \
        useradd -u ${UID} -g ${GID} -m -s /bin/bash ${USERNAME}; \
    fi \
 && apt-get update && apt-get install -y --no-install-recommends sudo \
 && echo "${USERNAME} ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/${USERNAME} \
 && rm -rf /var/lib/apt/lists/*

COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

USER ${USERNAME}
WORKDIR /workspace

RUN echo "source /opt/ros/jazzy/setup.bash" >> ~/.bashrc \
 && echo "[ -f /workspace/install/setup.bash ] && source /workspace/install/setup.bash" >> ~/.bashrc

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["bash"]
