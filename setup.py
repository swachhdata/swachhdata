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
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
        'Programming Language :: Python :: 3.14',
        'Development Status :: 4 - Beta'
    ],
    packages=setuptools.find_namespace_packages(include=['swachhdata', 'swachhdata.*']),
    python_requires='>=3.9',
    install_requires=[
        # Lower bounds are the oldest versions tested (see ci/requirements-min.txt).
        # There are no upper bounds: CI tests the latest releases every week.
        'numpy>=1.21',
        'pandas>=1.3',
        'tqdm>=4.62',
        'beautifulsoup4>=4.9.3',
        'lxml>=4.6.3',
        'contractions>=0.1.72',
        'nltk>=3.6.5',
        'spacy>=3.0',
        'num2words>=0.5.10',
        'emoji>=2.2'
    ],
    extras_require={
        'image': [
            'opencv-python>=4.5.1',
            'requests>=2.25',
        ],
        'test': [
            'pytest>=7',
        ],
    }
)
