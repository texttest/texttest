#!/usr/bin/env python3
from distutils.core import setup
import os

os.chdir("../lib")
setup(name='logconfiggen',
      version='0.1',
      py_modules=["logconfiggen"]
      )
