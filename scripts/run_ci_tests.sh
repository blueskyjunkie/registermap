#!/usr/bin/env bash
#
# Copyright (c) 2026 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

./run_formatting.sh
.venv/bin/mypy registermap
.venv/bin/pytest tests/ci

.venv/bin/pytest --cov=registermap --cov-report=term-missing tests/ci/unit
