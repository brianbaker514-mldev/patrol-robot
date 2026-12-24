from glob import glob
from setuptools import setup

NAME = 'patrol_imu_cmp10a'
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
    entry_points={'console_scripts': ['imu_node = patrol_imu_cmp10a.imu_node:main', 'imu_configure = patrol_imu_cmp10a.imu_configure:main']},
)
