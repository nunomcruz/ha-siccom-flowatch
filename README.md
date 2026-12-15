# SICCOM mini Flowatch 3 WiFi for Home Assistant

A local-polling Home Assistant integration for SICCOM mini FLOWATCH® 3 WiFi condensate pumps. It reads the pumps' own web interface; no cloud account is involved.

Unofficial: not affiliated with or endorsed by SICCOM. The brand icon belongs to SICCOM and is used only to identify the devices.

## What you get

One device per pump (identified by its MAC address), with:

- sensors: pump cycles, running hours, pump and water temperature, alarm counters (high temperature, overheating, ice, high level), alarm thresholds, last maintenance, first service date and firmware version;
- binary sensors (problem class) for the four alarm states.

## How the pumps behave, and why the integration is built this way

The pumps form their own Wi-Fi mesh. One of them, the master, is the access point and DHCP server; the others join it. They only join your home network for the moment it takes to send an alarm e-mail, then go back to the mesh. To read them, something on your network must be a client of that mesh.

After a power cut the master hands out addresses again, in order of arrival, so the address of each pump is not stable. On top of that, the drop-down in a pump's web interface switches which pump that address describes, and the choice sticks: from then on every page served at that address describes the selected pump. Selecting pumps through `GetIdx.cgi` on the master is not reliable either (the selection is global and the order of `ListPumpName` changes).

Every page the pumps serve (`Home_PumpDisplay.cgi`, `maintenances/MntCounters_PumpDisplay.cgi`, `maintenances/MntAlarms_PumpDisplay.cgi`) carries the `PumpName` it describes, and the home page also carries the `MacAddress`. So the integration does not care which address is which pump: every minute it reads the three pages from each address in a configured list, one request at a time, and files each answer under the pump it names. If a drop-down was changed, the data stays correct; the pump that lost its own address just becomes unavailable until the drop-down is set back. Temperatures reported as 0 are ignored (the previous value is kept), because the pumps report 0 for a reading they did not take.

## Network access

Home Assistant must be able to reach the mesh. One way, with a MikroTik router:

- a virtual Wi-Fi interface in station mode (here `wlan6`) joined to the pumps' mesh, with a DHCP client that does not add a default route;
- `masquerade` on that interface;
- a single `netmap` rule that maps a fixed range seen from the LAN (here `192.168.255.0/24`) onto the mesh subnet, kept up to date by a script run from the DHCP client whenever it gets a lease.

```
/ip firewall nat add chain=srcnat action=masquerade out-interface=wlan6 comment="NAT to AC pumps"
/ip firewall nat add chain=dstnat action=netmap dst-address=192.168.255.0/24 \
    to-addresses=10.84.65.0/24 in-interface-list=LAN comment="PumpNat"
/system script add name=pump-nat dont-require-permissions=yes source={
  :local addr [/ip dhcp-client get [find interface=wlan6] address]
  :if ([:len $addr] > 0) do={
    :local slash [:find $addr "/"]
    :local target ([:tostr ([:toip [:pick $addr 0 $slash]] & 255.255.255.0)] . "/24")
    :local rule [/ip firewall nat find comment="PumpNat"]
    :if ([:tostr [/ip firewall nat get $rule to-addresses]] != $target) do={
      /ip firewall nat set $rule to-addresses=$target
      :log info ("pump-nat: 192.168.255.0/24 now maps to " . $target)
    }
  }
}
/ip dhcp-client set [find interface=wlan6] script=":if (\$bound=1) do={/system script run pump-nat}"
```

With this, `192.168.255.n` always reaches the n-th address of the mesh, whatever subnet the master picks.

## Installation

Through HACS: add this repository as a custom repository (type *Integration*), install it and restart Home Assistant. Or copy `custom_components/siccom_flowatch` into your `config/custom_components` folder and restart.

Then add the integration in *Settings → Devices & services*. The only setting is the list of addresses to scan: single addresses or ranges such as `192.168.255.1-10`, separated by commas. It can be changed later with *Configure* on the integration's page.

Requires Home Assistant 2026.3 or later (for the bundled brand icon).

## Tested with

Three mini FLOWATCH® 3 WiFi pumps, firmware `V 2. 5. 2. 0 date: 29/07/2020`.
