import datetime

import registermap

myMap = registermap.RegisterMap()

m1 = myMap.add_module("module1")
m1["bool-parameter"] = True
m1["float-parameter"] = 3.14

r1 = m1.addRegister("register1")
r1["int-parameter"] = 31
r1["string-parameter"] = "some value"

local_field = r1.addField("localField1", [3, 0])
local_field["field-parameter"] = "local field metadata"

global_field = r1.addField("globalField1", [7, 4], is_global=True)
global_field["field-parameter"] = "global field metadata"

registermap.save(
    f"/Users/russell/git/gitlab/registermap/data/registermap_main_{datetime.datetime.now().isoformat()}.yml",
    myMap,
)
