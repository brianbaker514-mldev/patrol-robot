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
    entry_points={'console_scripts': ['check_config = patrol_stm_bridge.site_config:main', 'bridge_node = patrol_stm_bridge.bridge_node:main', 'stm_test = patrol_stm_bridge.stm_test:main']},
)
