#!/usr/bin/env bash

#
# Copyright (c) 2026 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

uv run ruff format .
uv run ruff check --fix registermap tests
