from setuptools import setup

NAME = 'patrol_example_robot'
setup(
    name=NAME, version='0.9.0', packages=[NAME],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + NAME]),
        ('share/' + NAME, ['package.xml']),
        ('share/' + NAME + '/config', ['config/wheel_odometry.yaml']),
    ],
    install_requires=['setuptools'], zip_safe=True,
    maintainer='KronDev', maintainer_email='dev@krondev.com',
    description=NAME, license='Proprietary',
    entry_points={'console_scripts': [
        'speed_bridge = patrol_example_robot.speed_bridge:main', 'battery_watch = patrol_example_robot.battery_watch:main',
        'visit = patrol_example_robot.visit:main']},
)
