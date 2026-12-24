from glob import glob
from setuptools import setup

NAME = 'patrol_stm_bridge'
setup(
    name=NAME, version='0.9.0', packages=[NAME],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + NAME]),
        ('share/' + NAME, ['package.xml']),
        ('share/' + NAME + '/config', glob('config/*')),
    ],
    install_requires=['setuptools'], zip_safe=True,
    maintainer='KronDev', maintainer_email='dev@krondev.com',
    description=NAME, license='Proprietary',
    entry_points={'console_scripts': ['bridge_node = patrol_stm_bridge.bridge_node:main', 'motion_test = patrol_stm_bridge.motion_test:main', 'vector_probe = patrol_stm_bridge.vector_probe:main']},
)
