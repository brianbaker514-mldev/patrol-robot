from glob import glob
from setuptools import setup

NAME = 'patrol_safety'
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
    entry_points={'console_scripts': ['supervisor_node = patrol_safety.supervisor_node:main']},
)
