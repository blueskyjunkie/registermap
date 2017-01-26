#!/usr/bin/env bash

outputFile=.pypirc

username=${1}
password=${2}

echo "" >${outputFile}
echo "[pypi]" >>${outputFile}
echo "username:${username}" >>${outputFile}
echo "password:${password}" >>${outputFile}
echo " " >>${outputFile}
echo "[warehouse]" >>${outputFile}
echo "repository:https://upload.pypi.org/legacy/" >>${outputFile}
echo "username:${username}" >>${outputFile}
echo "password:${password}" >>${outputFile}
