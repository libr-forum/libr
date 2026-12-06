#!/usr/bin/env python3
"""Write a compose file for a LIBR testbed with M moderators and D DB nodes.

Same shape as testbed/compose.yml: two isolated NAT networks; relays, the seed server
and two public DB nodes sit on both; every other DB node, moderator and the bench
client sits on one, so cross-network traffic goes through circuit relays.
Usage: gen.py MODS DBS > compose.json   (JSON is valid compose YAML)
"""
import json
import sys

mods, dbs = int(sys.argv[1]), int(sys.argv[2])
ctl_env = {
    "LIBR_COMMUNITIES": "/out/communities",
    "LIBR_RELAYS": "${RELAYS}",
    "LIBR_SEED_URLS": "http://seed:3000",
    "LIBR_LISTEN": "/ip4/0.0.0.0/tcp/4001",
}
db_env = {
    "LIBR_DATA_DIR": "/data",
    "LIBR_COMMUNITIES": "/out/communities",
    "LIBR_LISTEN": "/ip4/0.0.0.0/tcp/4001",
    "LIBR_RELAYS": "${RELAYS}",
    "LIBR_BOOTSTRAP": "${BOOT}",
    "LIBR_SEED_URLS": "http://seed:3000",
    "LIBR_PRIVATE": "1",
}
both = ["nat1", "nat2"]
svc = {
    "seed": {"image": "libr-seed", "networks": both},
}
for r in ("relay-a", "relay-b"):
    key = "${RELAY_A_KEY}" if r == "relay-a" else "${RELAY_B_KEY}"
    svc[r] = {"image": "libr-relay", "networks": both,
              "environment": {"LIBP2P_PRIV_KEY": key, "LIBR_LISTEN": "/ip4/0.0.0.0/tcp/4001"}}
for i in range(1, dbs + 1):
    env = dict(db_env)
    nets = both if i <= 2 else [both[i % 2]]
    if i <= 2:
        env.update(LIBR_PRIVATE="0", LIBR_PUBLIC="1")
    svc[f"db{i}"] = {"image": "libr-db", "environment": env, "networks": nets,
                     "volumes": ["./out:/out:ro", f"./out/keys/db{i}.key:/data/node.key:ro"]}
for i in range(1, mods + 1):
    svc[f"mod{i}"] = {"image": "libr-ctl", "user": "${HOST_USER}", "volumes": ["./out:/out"],
                      "environment": ctl_env, "restart": "on-failure", "networks": [both[i % 2]],
                      "command": ["mod", "serve", "-key", f"/out/keys/mod{i}.key",
                                  "-votes", f"/out/mod{i}.votes", "-report-policy=keyword:remove-me"]}
# Long-lived, so netem can shape it before the bench runs in it (docker compose exec).
svc["client"] = {"image": "libr-ctl", "user": "${HOST_USER}", "volumes": ["./out:/out"],
                 "environment": ctl_env, "networks": ["nat1"], "entrypoint": ["sleep", "infinity"]}
json.dump({"services": svc, "networks": {"nat1": {"internal": True}, "nat2": {"internal": True}}},
          sys.stdout, indent=1)
