"""The catalogue: one entry per spawnable Gazebo model.

`build_collection.py` reads this and nothing else decides what gets built. A
model's `slug` is its directory name under `models/`, which is also the name it
answers to as `model://<slug>` — so slugs are stable and must not be renamed
casually.

Provenance lives here rather than in a generated file so that a description's
origin is reviewable in the same diff as the description itself.
"""

# Upstream repositories, pinned. Keyed by the short name used in ORIGINS below.
SOURCES = {
    "andino":       ("https://github.com/Ekumen-OS/andino",                    "3da85f75fc0a262fe2c78188270d8799a601c9cf", "BSD-3-Clause"),
    "articubot":    ("https://github.com/joshnewans/articubot_one",            "cd1eb0f503012a65552fd088cdbd9cf8ac133cbc", None),
    "diffbot":      ("https://github.com/ros-controls/ros2_control_demos",     "0d9df42ab19bc3f8f53b04f8d43ae7ae9857cd64", "Apache-2.0"),
    "ftcsim":       ("https://github.com/osrf/ftcsim",                         "f2fcefee098cf1054e4ea05f70a823b4672f8c69", "Apache-2.0"),
    "linorobot2":   ("https://github.com/linorobot/linorobot2",                "90cc23b37a4154c71e5b97924013d6f8c076722c", "Apache-2.0"),
    "roboeagles":   ("https://github.com/RoboEagles4828/ros2-swerve-controller","d2d99da7c9921533a793e40645c4667e0c0262f2", "Apache-2.0"),
    "romi_ros1":    ("https://github.com/charlie51135/robot-sim",              "b52f5fe7f193f85444d62263cbbebc7924251e4f", None),
    "rosbot":       ("https://github.com/husarion/rosbot_ros",                 "7c7bfa449011905be63442b6c0ca98b35131cabc", "Apache-2.0"),
    "sam_bot":      ("https://github.com/ros-navigation/navigation2_tutorials","050a2d6e8bb82e0ff7baa92f41d77be9d79ebcb8", "Apache-2.0"),
    "turtlebot3":   ("https://github.com/ROBOTIS-GIT/turtlebot3",              "fc817ce3073af1d6032397c64504134882af5e9a", "Apache-2.0"),
    "turtlebot4":   ("https://github.com/turtlebot/turtlebot4",                "7fd29fb420e906f3aca4a904adb54b69b11c7c00", "Apache-2.0"),
    "uwreact":      ("https://github.com/uwreact/uwreact_robot",               "14faefad36cbc166761515fdcc837d0ec1a536fb", "BSD-3-Clause"),
    "varveropoulos":("https://github.com/LeonidasVarveropoulos/robot-frc",     "b6fb64ef2c6e6a05f97b2f2ac73fa93bd74833c3", None),
    "authored":     (None, None, "BSD-3-Clause"),
}

# Extra packages the descriptions include but that are not themselves
# catalogued. Fetched into a scratch tree only so xacro can resolve them; the
# geometry they contribute is baked into the generated output.
DEPENDENCIES = [
    ("irobot_create_description",      "https://github.com/iRobotEducation/create3_sim",                 "1fccb769708860267a5c90a10110308fa3faa785", "irobot_create_common/irobot_create_description"),
    ("irobot_create_control",          "https://github.com/iRobotEducation/create3_sim",                 "1fccb769708860267a5c90a10110308fa3faa785", "irobot_create_common/irobot_create_control"),
    ("husarion_components_description","https://github.com/husarion/husarion_components_description",    "090941a01fe9d219eb65283bd47680598d5b3ecb", "."),
    ("ros2_control_demo_description",  "https://github.com/ros-controls/ros2_control_demos",             "0d9df42ab19bc3f8f53b04f8d43ae7ae9857cd64", "ros2_control_demo_description"),
    ("depthai_descriptions",           "https://github.com/luxonis/depthai-ros",                         "887248d72cc6b9515793f828645346408b9cad47", "depthai_descriptions"),
]

# Sparse checkouts of the catalogued repositories, as `fetch_models.sh` used to
# produce them. Kept so the collection can be regenerated from scratch.
CHECKOUTS = [
    ("sam_bot",               "sam_bot",       "sam_bot_description"),
    ("diffbot",               "diffbot",       "example_2"),
    ("articubot_one",         "articubot",     "description"),
    ("frc_uwreact",           "uwreact",       "uwreact_description"),
    ("linorobot2",            "linorobot2",    "linorobot2_description"),
    ("rosbot",                "rosbot",        "rosbot_description"),
    ("andino",                "andino",        "andino_description"),
    ("turtlebot4",            "turtlebot4",    "turtlebot4_description"),
    ("turtlebot3",            "turtlebot3",    "turtlebot3_description"),
    ("romi_ros1",             "romi_ros1",     "my_robot"),
    ("frc_swerve_roboeagles", "roboeagles",    "src/swerve_description"),
    ("frc_varveropoulos",     "varveropoulos", "src/robot_urdf"),
    ("ftcsim",                "ftcsim",        "models"),
]

# --- the models themselves ------------------------------------------------
#
# kind "xacro"  : expand with xacro, then convert URDF -> SDF
# kind "sdf"    : an upstream Gazebo model directory, converted in place
#
# `group` only drives README ordering and the model.config category.
#
# `hull` names the collision meshes to replace with their convex hull. This is
# deliberately a short, explicit list rather than something inferred: a hull is
# the right proxy for a closed robot-body shell, and silently wrong for
# anything a robot drives inside of or reaches into. Hulling the 2013 arena
# would fill the field in solid; hulling an FTC chassis would seal the intake
# shut. Neither failure shows up until a simulation behaves strangely, so the
# default everywhere is to decimate the collision mesh and leave its shape
# alone.

MODELS = [
    # ---- authored in this repository ------------------------------------
    dict(slug="romi", group="authored", origin="authored", kind="xacro",
         source="checkout/romi_description/urdf/romi.urdf",
         title="Pololu Romi 32U4",
         blurb="Differential drive, primitives only. Driven by the built-in "
               "gz-sim-diff-drive-system plugin: loads and moves immediately."),
    dict(slug="romi_ros2_control", group="authored", origin="authored", kind="xacro",
         source="checkout/romi_description/urdf/romi_ros2_control.urdf",
         title="Pololu Romi 32U4 (ros2_control)",
         blurb="Geometrically identical to `romi`, but actuated through "
               "gz_ros2_control and diff_drive_controller instead."),

    # ---- differential drive, ROS 2 + Gazebo Sim --------------------------
    dict(slug="andino", group="diffdrive", origin="andino", kind="xacro",
         source="checkout/andino/andino_description/urdf/andino.urdf.xacro",
         title="Ekumen Andino",
         blurb="Low-cost educational differential drive: Raspberry Pi 4, two DC "
               "motors with encoders, RPLIDAR. Cleanly separated xacro macros."),
    dict(slug="linorobot2_2wd", group="diffdrive", origin="linorobot2", kind="xacro",
         source="checkout/linorobot2/linorobot2_description/urdf/robots/2wd.urdf.xacro",
         title="linorobot2 2WD",
         blurb="Two-wheel differential base. Upstream ships the mesh paths "
               "commented out, so this renders as primitives."),
    dict(slug="linorobot2_4wd", group="diffdrive", origin="linorobot2", kind="xacro",
         source="checkout/linorobot2/linorobot2_description/urdf/robots/4wd.urdf.xacro",
         title="linorobot2 4WD",
         blurb="Four-wheel skid steer on the same chassis and sensor macros as the 2WD."),
    dict(slug="linorobot2_mecanum", group="diffdrive", origin="linorobot2", kind="xacro",
         source="checkout/linorobot2/linorobot2_description/urdf/robots/mecanum.urdf.xacro",
         title="linorobot2 mecanum",
         blurb="Mecanum variant, gz-sim-mecanum-drive-system. Same geometry as "
               "the 2WD/4WD — the interesting comparison is the drivetrain alone."),
    dict(slug="linorobot2_vattenkar", group="diffdrive", origin="linorobot2", kind="xacro",
         source="patched/vattenkar.urdf.xacro",
         # `source` is the patched copy the build reads; this is where it came from.
         upstream_path="linorobot2_description/urdf/robots/vattenkar.urdf.xacro",
         title="linorobot2 vattenkar",
         blurb="Community chassis variant. Patched during the build: upstream "
               "passes a wheel_torque argument the diff_drive_controller macro "
               "does not accept at this commit.",
         patched="Dropped the unsupported `wheel_torque` argument from the "
                 "diff_drive_controller invocation; the macro ignores torque "
                 "at this commit, so behaviour is unchanged."),
    dict(slug="rosbot", group="diffdrive", origin="rosbot", kind="xacro",
         source="checkout/rosbot/rosbot_description/urdf/rosbot.urdf.xacro",
         title="Husarion ROSbot 2R",
         blurb="Differential drive, driven through gz_ros2_control rather than "
               "the built-in Gazebo plugins. Includes the default LDR02 lidar "
               "and CAM11 depth camera components."),
    dict(slug="rosbot_xl", group="diffdrive", origin="rosbot", kind="xacro",
         source="checkout/rosbot/rosbot_description/urdf/rosbot_xl.urdf.xacro",
         title="Husarion ROSbot XL",
         blurb="Mecanum-capable successor to the 2R, same ros2_control stack."),
    dict(slug="turtlebot3_burger", group="diffdrive", origin="turtlebot3", kind="xacro",
         source="checkout/turtlebot3/turtlebot3_description/urdf/turtlebot3_burger.urdf",
         title="TurtleBot3 Burger",
         blurb="The most-copied differential-drive URDF in robotics. Two wheels, "
               "one caster, a 360 laser."),
    dict(slug="turtlebot3_waffle", group="diffdrive", origin="turtlebot3", kind="xacro",
         source="checkout/turtlebot3/turtlebot3_description/urdf/turtlebot3_waffle.urdf",
         title="TurtleBot3 Waffle",
         blurb="Larger TurtleBot3 with an Intel RealSense and a much heavier base mesh."),
    dict(slug="turtlebot3_waffle_pi", group="diffdrive", origin="turtlebot3", kind="xacro",
         source="checkout/turtlebot3/turtlebot3_description/urdf/turtlebot3_waffle_pi.urdf",
         title="TurtleBot3 Waffle Pi",
         blurb="Waffle with a Raspberry Pi camera in place of the RealSense."),
    dict(slug="turtlebot4_lite", group="diffdrive", origin="turtlebot4", kind="xacro",
         source="checkout/turtlebot4/turtlebot4_description/urdf/lite/turtlebot4.urdf.xacro",
         title="TurtleBot4 Lite",
         blurb="iRobot Create 3 base with an OAK-D-Lite. The Create 3 geometry is "
               "pulled in from irobot_create_description and baked in here."),
    dict(slug="turtlebot4_standard", group="diffdrive", origin="turtlebot4", kind="xacro",
         source="checkout/turtlebot4/turtlebot4_description/urdf/standard/turtlebot4.urdf.xacro",
         title="TurtleBot4 Standard",
         blurb="Create 3 base plus the sensor tower, OAK-D-Pro and RPLIDAR. The "
               "most detailed description in the collection.",
         hull=["shell_collision.dae"]),
    dict(slug="sam_bot", group="diffdrive", origin="sam_bot", kind="xacro",
         source="checkout/sam_bot/sam_bot_description/src/description/sam_bot_description.urdf",
         title="sam_bot",
         blurb="From the Nav2 setup tutorial. Six links, all primitives — the one "
               "to hand a student who has never seen a URDF. Upstream leaves three "
               "links with no <inertial>; see UPSTREAM.md."),
    dict(slug="diffbot", group="diffdrive", origin="diffbot", kind="xacro",
         source="checkout/diffbot/example_2/description/urdf/diffbot.urdf.xacro",
         title="diffbot",
         blurb="The canonical minimal ros2_control differential drive, from "
               "ros2_control_demos example 2."),

    # ---- written for Gazebo Classic --------------------------------------
    dict(slug="articubot_one", group="classic", origin="articubot", kind="xacro",
         source="checkout/articubot_one/description/robot.urdf.xacro",
         title="Articubot One",
         blurb="Josh Newans' build-along robot from the Articulated Robotics "
               "series. Excellent teaching structure; still targets "
               "libgazebo_ros_diff_drive, so the plugin block needs porting."),
    dict(slug="romi_ros1", group="classic", origin="romi_ros1", kind="xacro",
         source="checkout/romi_ros1/my_robot/description/urdf/romi.urdf.xacro",
         title="Romi (ROS 1 Noetic)",
         blurb="The Romi description behind the ROS Noetic Romi stack, including a "
               "scanned chassis mesh. Fetch this for the real chassis geometry; "
               "the plugins are Gazebo Classic.",
         hull=["romi_chassis_low.stl", "left_wheel2.stl", "right_wheel2.stl"]),

    # ---- FRC and FTC -----------------------------------------------------
    dict(slug="frc_swerve_roboeagles", group="frc", origin="roboeagles", kind="xacro",
         source="checkout/frc_swerve_roboeagles/swerve_description/urdf/robots/swerve.urdf.xacro",
         title="FRC 4828 swerve",
         blurb="Four swerve modules, each an axle joint plus a wheel joint, with "
               "ros2_control interfaces. The only ROS 2 FRC swerve URDF I found."),
    dict(slug="frc_varveropoulos_diff", group="frc", origin="varveropoulos", kind="xacro",
         source="checkout/frc_varveropoulos/robot_urdf/urdf/robot.urdf.xacro",
         title="FRC differential (Varveropoulos)",
         blurb="Differential-drive FRC robot from a ROS 1 Melodic stack, circa 2020."),
    dict(slug="frc_varveropoulos_swerve", group="frc", origin="varveropoulos", kind="xacro",
         source="checkout/frc_varveropoulos/robot_urdf/urdf/swerve_robot.urdf.xacro",
         title="FRC swerve (Varveropoulos)",
         blurb="Swerve variant of the same robot — useful as a second opinion on "
               "how to lay out a swerve module."),
    dict(slug="frc_uwreact_2019", group="frc", origin="uwreact", kind="xacro",
         source="checkout/frc_uwreact/uwreact_description/urdf/2019/robot.xacro",
         title="UW REACT 2019",
         blurb="Primitives only, clean parameters.xacro separation. The most "
               "professionally written FRC description here, and the smallest."),

    # ---- FTC / FRC field models, native SDF ------------------------------
    dict(slug="ftc_robot", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/ftc_robot",
         title="FTC robot (2013)",
         blurb="Team Landroids 4200 robot, heavily modified, from OSRF's ftcsim."),
    dict(slug="ftc_robot2", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/ftc_robot2",
         title="FTC robot 2 (2013)",
         blurb="Second FTC robot from the same 2013 season set."),
    dict(slug="ftc_arena_2013", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/ftc_arena_2013",
         title="FTC arena (2013)",
         blurb="The 2013 FTC field. Official FIRST field geometry in a simulator "
               "format is otherwise nonexistent."),
    dict(slug="frc_arena_2013", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/frc_arena_2013",
         title="FRC arena (2013)",
         blurb="The 2013 FRC field, from the same source."),
    dict(slug="ftc_tower", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/ftc_tower", title="FTC tower",
         blurb="Field element for the 2013 FTC game."),
    dict(slug="ftc_frisbee", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/ftc_frisbee", title="FRC frisbee (2013)",
         blurb="The Ultimate Ascent disc: 11 inch diameter, 0.175 kg.",
         # Upstream's tensor is not physically possible — ixx + iyy = 0.00252
         # is less than izz = 0.0063941, so no rigid body has it, and Gazebo
         # refuses to load the model at all (Error Code 19). Recomputed as a
         # solid cylinder from the mesh's own dimensions: r = 0.1397 m,
         # h = 0.03556 m, m = 0.175 kg, giving Izz = mr^2/2 and
         # Ixx = Iyy = m(3r^2 + h^2)/12.
         sdf_patch=[("<ixx>.00126</ixx>", "<ixx>0.000872</ixx>"),
                    ("<iyy>.00126</iyy>", "<iyy>0.000872</iyy>"),
                    ("<izz>.0063941</izz>", "<izz>0.001708</izz>")],
         patched="Inertia recomputed as a solid cylinder from the mesh's own "
                 "dimensions (r = 0.1397 m, h = 0.03556 m, m = 0.175 kg). "
                 "Upstream's tensor violated the triangle inequality "
                 "(ixx + iyy < izz) and Gazebo refused to load it."),
    dict(slug="ftc_red_ring", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/ftc_red_ring", title="FTC ring (red)",
         blurb="Game piece."),
    dict(slug="ftc_blue_ring", group="ftc", origin="ftcsim", kind="sdf",
         source="checkout/ftcsim/models/ftc_blue_ring", title="FTC ring (blue)",
         blurb="Game piece."),
]

GROUPS = {
    "authored":  "Written for this collection",
    "diffdrive": "Differential drive, ROS 2 + Gazebo Sim",
    "classic":   "Gazebo Classic era (plugins need porting)",
    "frc":       "FRC",
    "ftc":       "FTC / FRC field models",
}

# Controller configuration worth carrying alongside a model, as
# slug -> [(source path relative to the checkout tree, destination name)].
CONTROLLER_CONFIG = {
    "romi_ros2_control":     [("romi_description/config/romi_controllers.yaml", "romi_controllers.yaml")],
    "diffbot":               [("diffbot/example_2/bringup/config/diffbot_controllers.yaml", "diffbot_controllers.yaml")],
    "frc_swerve_roboeagles": [("frc_swerve_roboeagles/swerve_description/config/controllers.yaml", "controllers.yaml")],
    "frc_uwreact_2019":      [("frc_uwreact/uwreact_description/config/2019_robot.yaml", "2019_robot.yaml")],
    "romi_ros1":             [("romi_ros1/my_robot/config/controllers.yaml", "controllers.yaml")],
    "rosbot":                [("rosbot/rosbot_description/config/rosbot/basic.yaml", "components.yaml")],
    "rosbot_xl":             [("rosbot/rosbot_description/config/rosbot_xl/basic.yaml", "components.yaml")],
}

# Licence files to copy in, as origin -> path within the checkout tree.
LICENSE_FILES = {
    "andino":       "andino/andino_description/LICENSE",
    "diffbot":      "diffbot/LICENSE",
    "ftcsim":       "ftcsim/LICENSE",
    "linorobot2":   "linorobot2/LICENSE",
    "roboeagles":   "frc_swerve_roboeagles/LICENSE",
    "rosbot":       "rosbot/LICENSE",
    "turtlebot3":   "turtlebot3/LICENSE",
    "turtlebot4":   "turtlebot4/LICENSE",
    "uwreact":      "frc_uwreact/LICENSE",
}
