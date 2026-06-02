from setuptools import setup, find_packages

setup(
    name="Rule_Endogeny",
    version="1.0.0",
    description="Non-equilibrium Steady-State Information Compression System",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        "numpy>=1.21.0",
    ],
    extras_require={
        "gpu": ["cupy", "torch", "numba"],
        "full": ["psutil", "cupy", "torch", "numba"],
    },
    entry_points={
        "console_scripts": [
            "rule-endogeny=__main__:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    },
)
