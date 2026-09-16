#!/usr/bin/env bash

#
# Copyright (c) 2026 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

exporters=("c" "cpp" "yaml" "rust")

for exporter in "${exporters[@]}"; do
  make -C "tests/ci/export/${exporter}" all
done
