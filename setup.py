import os
import re

import setuptools

here = os.path.abspath(os.path.dirname(__file__))

with open(os.path.join(here, 'README.md'), 'r', encoding='utf-8') as fh:
    long_description = fh.read()

# Read the metadata without importing the package (which needs its dependencies).
with open(os.path.join(here, 'swachhdata', '__init__.py'), encoding='utf-8') as fh:
    meta = dict(re.findall(r"^__(\w+)__ = '([^']*)'", fh.read(), re.M))

setuptools.setup(
    name='swachhdata',
    version=meta['version'],
    author=meta['author'],
    author_email='sethkritik@gmail.com',
    description='Data cleaning made easy with swachhdata',
    long_description=long_description,
    long_description_content_type='text/markdown',
    url=meta['url'],
    classifiers=[
        'Natural Language :: English',
        'License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0)',
        'Operating System :: OS Independent',
        'Programming Language :: Python :: 3',
        'Development Status :: 4 - Beta'
    ],
    packages=setuptools.find_namespace_packages(include=['swachhdata', 'swachhdata.*']),
    python_requires='>=3.8',
    install_requires=[
        'numpy>=1.19',
        'pandas>=1.1.4',
        'tqdm>=4.41.1',
        'beautifulsoup4>=4.6.3',
        'lxml>=4.6',
        'contractions>=0.0.25',
        'nltk>=3.6.5',
        'spacy>=3.0',
        'num2words>=0.5.10',
        'emoji>=2.2.0'
    ],
    extras_require={
        'image': [
            'opencv-python>=4.1.2.30',
            'requests>=2.20',
        ],
        'test': [
            'pytest>=7',
        ],
    }
)
