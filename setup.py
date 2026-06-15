from setuptools import setup, find_packages

setup(
    name="i8080_assembler",
    version="0.1.0",
    packages=find_packages(),
    entry_points={
        'console_scripts': [
            'i8080asm=i8080_assembler.assembler:main',
        ],
    },
    python_requires='>=3.7',
)
