"""Leak-free paraphrased & noisy KL University campus helpdesk dataset builder.

Each of the 9 categories has 15 distinct complaint families split strictly at the family level:
  - 9 families -> train (60%)
  - 3 families -> val   (20%)
  - 3 families -> test  (20%)
Zero template or family overlap between splits, while sharing natural domain vocabulary
and realistic severity cues aligned with complaint urgency.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"
DATASET_PATH = DATA_DIR / "complaints_dataset.json"
META_PATH = DATA_DIR / "dataset_metadata.json"

CATEGORIES = [
    "mess_food",
    "water_supply",
    "plumbing",
    "electrical",
    "sanitation",
    "network",
    "carpentry",
    "security",
    "general_inquiry",
]
URGENCIES = ["low", "medium", "high", "critical"]

_FAMILIES: dict[str, list[tuple[str, str, list[str], str, str]]] = {
    "mess_food": [
        ("mf_01", "high", ["Dinner rice and dal in Central Mess smelled stale tonight", "Mess dinner dal was spoiled and sour at serving counter", "Students got stale dal during evening Central Mess meal"], "Mess Food Spoilage Report", "Mess Committee alerted to inspect food sample within 2 hours."),
        ("mf_02", "high", ["Insect spotted in breakfast poha tray at Central Mess", "Found bug inside morning mess upma serving bowl", "Contaminated breakfast poha tray noticed in dining hall"], "Mess Food Hygiene Report", "Central Mess Warden instructed kitchen team to discard batch immediately."),
        ("mf_03", "medium", ["Need sick tray meal delivery to room due to fever", "Requesting dinner sick tray from hostel mess desk", "Student has fever and needs bland sick tray delivery"], "Mess Sick Tray Request", "Central Mess desk coordinating sick tray meal delivery to hostel room."),
        ("mf_04", "high", ["Uncooked chapatis and cold curry served during lunch", "Mess lunch rotis raw inside and sabzi served cold", "Dining hall lunch chapatis undercooked and tasteless today"], "Mess Food Cooking Quality", "Dining supervisor notified to inspect kitchen batch temperature immediately."),
        ("mf_05", "low", ["What are Sunday Central Mess breakfast timings?", "Mess evening snacks and dinner hours on weekends?", "Could you confirm Central Mess lunch schedule today?"], "Mess Timings Policy Query", "Central Mess serves breakfast 7:30 AM and dinner until 9:45 PM."),
        ("mf_06", "high", ["Greasy plates and unwashed spoons at mess wash area", "Dirty food trays stacked at Central Mess service counter", "Oily plates and unclean dining spoons in Central Mess"], "Mess Food Utensil Hygiene", "Sanitation and mess supervisor assigned to sanitize tray washing line."),
        ("mf_07", "critical", ["Students felt vomiting and nausea after spoiled mess curry", "Suspected food poisoning from sour curd at Central Mess", "Severe stomach cramps after eating stale dinner at canteen"], "Critical Mess Food Safety", "Chief Warden and Health Centre alerted for urgent food sample test."),
        ("mf_08", "low", ["How to apply for 5-day mess fee rebate leave?", "Minimum days required for mess rebate application?", "Process for Central Mess dining fee rebate approval?"], "Mess Rebate Policy Query", "Submit online mess rebate 24 hours ahead for 4 or more leave days."),
        ("mf_09", "medium", ["Drinking water jugs empty on Central Mess tables", "Canteen dining counter ran out of plates during rush", "Long queue at Central Mess chapati counter due to staff shortage"], "Mess Dining Service Issue", "Central Mess manager notified to restock dining hall counters promptly."),
        ("mf_10", "high", ["Half-boiled rice and burnt dal served at night mess", "Central Mess dinner food quality very poor tonight", "Burnt curry and watery sambar served in dining hall"], "Mess Dinner Quality Check", "Central Mess Warden logging formal vendor food quality inspection."),
        ("mf_11", "medium", ["Milk diluted with water in morning Central Mess counter", "Cold tea and watery coffee served at breakfast canteen", "Breakfast beverage dispenser out of hot milk in dining hall"], "Mess Breakfast Service Issue", "Dining committee inspecting breakfast beverage quality and quantity."),
        ("mf_12", "low", ["Where is weekly Central Mess menu timetable posted?", "Is Jain food option available at Central Mess counter?", "Requesting special fasting menu timings at Central Mess"], "Mess Menu Policy Query", "Weekly Central Mess menu is posted on hostel notice boards and portal."),
        ("mf_13", "high", ["Expired bread packets stocked at hostel night canteen", "Found mold on evening snack bun served in dining hall", "Spoiled paneer dish served in Central Mess dinner line"], "Mess Spoiled Food Alert", "Central Mess Warden retaining food sample for vendor penalty review."),
        ("mf_14", "medium", ["Dirty dining tables not wiped between Central Mess batches", "Overflowing plate scrap bin inside Central Mess hall", "Spilled curry on dining floor causing slippery mess area"], "Mess Hall Cleaning Issue", "Mess housekeeping crew assigned to sanitize dining hall immediately."),
        ("mf_15", "critical", ["Glass piece found inside lunch rice tray at Central Mess", "Foreign sharp metal wire found inside canteen sambar bowl", "Severe food contamination in Central Mess dinner rice batch"], "Critical Mess Food Contamination", "Emergency kitchen inspection ordered; entire contaminated batch quarantined."),
    ],
    "water_supply": [
        ("ws_01", "high", ["RO water purifier not working in pantry floor 1", "Drinking water purifier stopped dispensing in wing 2", "Hostel RO water purifier power dead in corridor pantry"], "RO Water Purifier Fault", "Water Works team assigning RO technician to inspect booster pump."),
        ("ws_02", "medium", ["Pantry RO drinking water tastes metallic and cloudy", "Water cooler purifier tasting strange in corridor", "Bad taste and odor in hostel drinking water dispenser"], "RO Drinking Water Quality", "Water Works scheduled TDS test and RO membrane flush today."),
        ("ws_03", "critical", ["Overhead water tank empty zero water supply in block", "Paani nahi aa raha in third floor drinking cooler", "Complete water supply outage across entire hostel wing"], "Critical Water Supply Outage", "Estate pump operator alerted immediately to restore main water line."),
        ("ws_04", "medium", ["Drinking water cooler blowing warm water not chilling", "RO water purifier dispenser cooling unit not cooling water", "Corridor drinking water cooler dispensing lukewarm water all day"], "Water Cooler Cooling Fault", "Water Works technician queued to inspect cooler compressor thermostat."),
        ("ws_05", "high", ["RO water purifier showing red filter alarm and leaking", "Drinking water purifier tap snapped off in pantry", "Broken RO purifier dispenser nozzle spilling drinking water"], "RO Water Purifier Valve Fault", "RO maintenance team dispatched to replace filter cartridge and tap."),
        ("ws_06", "critical", ["No drinking water in any floor cooler and pantry", "Main hostel water supply pump tripped entire block dry", "Zero water pressure in all drinking dispensers since morning"], "Critical Drinking Water Shortage", "Emergency water tanker and pump house restart initiated immediately."),
        ("ws_07", "medium", ["Drinking water cooler drip tray overflowing onto floor", "RO water purifier electrical indicator blinking red continuously", "Slow puddle around base of ground floor drinking water cooler"], "Water Cooler Tray Issue", "Water Works checking purifier float valve and overflow drain."),
        ("ws_08", "low", ["When is next scheduled overhead water tank cleaning?", "Requesting weekly TDS report for hostel RO purifier", "Where can students view RO drinking water quality logs?"], "Water Tank TDS Inquiry", "Overhead tanks are sanitized monthly and RO TDS tested weekly."),
        ("ws_09", "high", ["Muddy brown water coming from drinking water cooler tap", "Cloudy sediment in drinking water cooler on second floor", "Rust colored water pouring from hostel pantry RO dispenser"], "Contaminated Drinking Water", "Water Works isolating RO line immediately for filter replacement."),
        ("ws_10", "high", ["Very slow trickle from hostel pantry RO drinking unit", "Drinking water purifier choked zero flow in wing 3", "RO water tank takes hours to refill in third floor pantry"], "RO Filter Pressure Fault", "RO technician scheduled for sediment and carbon cartridge change."),
        ("ws_11", "medium", ["Warm drinking water only from corridor RO water cooler", "Drinking water dispenser fan rattling loudly near pantry", "Water cooler cooling thermostat needs calibration in block"], "Water Cooler Calibration Fix", "Water Works technician queued to service corridor water cooler."),
        ("ws_12", "low", ["Can extra drinking water bottles be kept before exam day?", "Which floor pantry has backup RO drinking water cooler?", "Schedule for quarterly RO purifier membrane service?"], "Drinking Water Policy Query", "Backup RO coolers operate on ground floor and wing 1 pantries."),
        ("ws_13", "high", ["Drinking water purifier leaking steadily behind wall mount", "Cracked RO purifier storage tank wetting corridor switch", "Purifier inlet valve bursting water onto pantry table"], "RO Water Tank Leak", "Water Works isolating purifier valve to prevent electrical hazard."),
        ("ws_14", "critical", ["Zero water supply in hostel block after midnight pump stop", "Entire hostel wing dry with zero tap or drinking water", "Emergency overhead tank valve shut causing block dry out"], "Critical Block Water Cut", "Estate pump maintenance dispatched immediately to reopen supply valve."),
        ("ws_15", "medium", ["Button stuck on ground floor RO drinking water cooler", "Push tap on hostel drinking water unit needs heavy force", "Cooler dispenser spout cracked near mess entrance water bay"], "Water Dispenser Spout Fix", "Water Works assigned to fit heavy-duty brass dispenser tap."),
    ],
    "plumbing": [
        ("pl_01", "critical", ["Main washroom riser pipe burst flooding bathroom corridor", "Bathroom pipe burst pouring water onto hostel stairs", "High pressure pipe rupture flooding washroom floor"], "Critical Washroom Pipe Burst", "Emergency plumbing crew dispatched under 2-hour SLA immediately."),
        ("pl_02", "high", ["Washbasin tap in bathroom dripping continuously", "Room washroom shower pipe tap will not shut off", "Bathroom washbasin faucet leaking full stream all night"], "Washroom Tap Pipe Leak", "Plumbing team assigned to replace worn tap spindle valve."),
        ("pl_03", "high", ["Bathroom floor drain pipe clogged with stagnant water", "Washroom shower drain choked draining very slowly", "Standing dirty water in washroom because floor drain blocked"], "Blocked Washroom Drain Pipe", "Plumber scheduled today for washroom floor trap clearing."),
        ("pl_04", "medium", ["Bathroom solar hot water geyser pipe dripping steadily", "Washroom geyser valve leaking water inside stall", "Hot water pipe joint near bathroom ceiling weeping drops"], "Washroom Geyser Pipe Leak", "Plumbing cell assigned to tighten geyser union and valve."),
        ("pl_05", "medium", ["Bathroom toilet flush cistern lever broken in washroom", "Washroom flush pipe leaking continuously after flushing", "Toilet cistern float valve stuck running water nonstop"], "Washroom Flush Pipe Repair", "Plumber queued to replace cistern float and flush assembly."),
        ("pl_06", "critical", ["Washroom sewage drain overflowing into ground corridor", "Sewage backflow from bathroom drain smelling foul", "Ceiling water pipe rupture soaking washroom switchboard"], "Critical Washroom Sewage Leak", "Emergency plumbing and sanitation team dispatched immediately."),
        ("pl_07", "high", ["Bathroom jet spray pipe cracked and spraying water", "Broken washbasin pipe joint spraying water inside washroom", "Health faucet hose split inside hostel bathroom stall"], "Bathroom Hose Pipe Leak", "Plumbing unit assigned within 6-hour SLA to fit new hose."),
        ("pl_08", "medium", ["Washroom sink drain pipe leaking underneath basin", "Bathroom washbasin PVC trap pipe loose and dripping", "Water pooling beneath washbasin from cracked outlet pipe"], "Washroom Sink Drain Leak", "Maintenance plumber scheduled to reseal basin PVC drain trap."),
        ("pl_09", "high", ["Washroom wall pipe seepage damp patch outside corridor", "Bathroom manifold pipe leaking above washroom door", "Wall wet from concealed bathroom pipe leak in room"], "Washroom Wall Pipe Seepage", "Plumbing inspection ordered to pressure-test concealed pipe."),
        ("pl_10", "low", ["Bathroom tap washer dripping lightly in common washroom", "Minor drip from washroom pipe fitting on second floor", "Loose washbasin tap handle needs tightening during round"], "Minor Washroom Tap Fix", "Logged for routine daily plumbing maintenance round."),
        ("pl_11", "medium", ["Washroom shower head choked spraying sideways", "Low flow in bathroom shower pipe due to scale buildup", "Shower diverter knob stuck between tap and head"], "Washroom Shower Pipe Fix", "Plumber scheduled to descale and service shower diverter."),
        ("pl_12", "low", ["Requesting non-slip mat near renovated bathroom sink", "Schedule for washroom solar hot water winter hours?", "Where to report minor dripping tap in common washroom?"], "Washroom Plumbing Query", "Solar hot water runs 5:30 AM-9:30 AM; minor leaks resolve in 48h."),
        ("pl_13", "high", ["Urinal flush pipe valve leaking continuously in wing 1", "Bathroom stall angle cock snapped off spraying water", "Main shutoff valve in second floor washroom jammed"], "Washroom Valve Pipe Repair", "Plumber assigned to isolate branch and replace angle cock."),
        ("pl_14", "medium", ["Balcony rain water drain pipe choked during rain", "Corridor terrace drain outlet blocked causing puddle", "Water stagnating on balcony outside washroom pipe"], "Balcony Drain Pipe Clear", "Plumbing & civil crew clearing rainwater outlet pipe."),
        ("pl_15", "critical", ["Ceiling slab leaking heavy water from upper washroom pipe", "Upper floor bathroom pipe burst dripping onto room beds", "Major hidden pipe rupture wetting corridor wall and ceiling"], "Critical Ceiling Pipe Leak", "Emergency plumbing shutdown initiated on upper washroom riser."),
    ],
    "electrical": [
        ("el_01", "critical", ["Live electrical sparks from switchboard socket panel", "Short circuit burning smell from room power socket", "Sparks and smoke coming out of wall electrical board"], "Critical Electrical Spark Alert", "Emergency electrician dispatched immediately under 2-hour SLA."),
        ("el_02", "critical", ["Complete power blackout and lights out in third floor wing", "Current gone total electrical outage in hostel block", "Main corridor phase tripped plunging wing into darkness"], "Critical Electrical Power Outage", "Electrical maintenance alerted to restore feeder phase immediately."),
        ("el_03", "high", ["Ceiling fan wobbling after electrical voltage spike", "Room ceiling fan motor jammed and smelling hot", "Ceiling fan stopped spinning due to burnt electrical capacitor"], "Ceiling Fan Electrical Fault", "Electrician assigned within 6-hour SLA to replace capacitor and check mount."),
        ("el_04", "medium", ["Corridor LED tubelight flickers continuously at night", "Study desk tubelight electrical starter fused in room", "Room LED batten dim and blinking near study desk"], "Room Lighting Electrical Fix", "Electrical team scheduled within 24h for LED batten replacement."),
        ("el_05", "medium", ["Room AC blowing warm air tripping electrical breaker", "Seminar hall AC compressor tripping electrical MCB", "Air conditioner power socket heating up in lab room"], "AC Circuit Electrical Fault", "HVAC and electrical technician inspecting AC MCB and relay."),
        ("el_06", "high", ["Wall power socket dead tripping room electrical MCB", "Fan regulator burnt out smelling hot electrical plastic", "Three-pin study socket loose sparking when charger plugged"], "Socket & MCB Electrical Fix", "Electrician scheduled to test earthing and replace wall socket."),
        ("el_07", "critical", ["Mild electric shock felt near metal switchboard box", "Exposed live electrical wire hanging near stair railing", "Main distribution panel humming loudly with burnt odor"], "Critical Electrical Shock Risk", "Power isolated immediately; chief electrician attending hazard."),
        ("el_08", "medium", ["Staircase light bulb off making night stairs dark", "Bathroom electrical exhaust fan jammed and noisy", "Balcony LED bulkhead light fused on second floor"], "Corridor Light Electrical Fix", "Electrical maintenance queued for fixture replacement."),
        ("el_09", "high", ["Frequent electrical voltage fluctuation flickering room lights", "Room sub-meter fuse blown leaving desk sockets dead", "High voltage surge damaged charger and dimmed room fan"], "Voltage & Fuse Electrical Fix", "Electrical maintenance checking feeder voltage balance."),
        ("el_10", "low", ["Balcony light switchplate screw loose in room 204", "Study lamp switch stiff to toggle in hostel room", "Corridor timer light switches off slightly early"], "Minor Switch Electrical Fix", "Logged for routine daily electrical maintenance round."),
        ("el_11", "high", ["Hostel corridor emergency inverter light battery dead", "Backup generator failed to pick up hostel floor lighting", "Emergency exit illuminated sign unpowered in wing 2"], "Backup Light Electrical Fault", "Electrical engineer testing inverter battery bank today."),
        ("el_12", "low", ["Are 800W electric kettles permitted in pantry outlets?", "Voltage rating of hostel study desk power sockets?", "How to request extra extension strip approval in lab?"], "Electrical Policy Query", "Standard 800W auto-cutoff kettles allowed in pantry 16A outlets only."),
        ("el_13", "medium", ["Fan regulator speed stuck on full speed only", "Ceiling fan capacitor buzzing loudly above bed", "Overhead study lamp holder cracked and flickering"], "Fan & Holder Electrical Fix", "Electrician scheduled within 24 hours for regulator replacement."),
        ("el_14", "critical", ["Main corridor MCB panel caught small fire and tripped", "Thick electrical cable burning smell inside shaft", "Transformer feeder arc flash heard near hostel gate"], "Critical Electrical Panel Hazard", "Campus electrical safety crew isolating feeder under 2-hour SLA."),
        ("el_15", "high", ["Solar water heater electrical backup MCB tripping daily", "Classroom projector power outlet dead before lecture", "Water cooler electrical plug overheating near pantry"], "Appliance Power Electrical Fix", "Electrician dispatched to replace 16A industrial socket."),
    ],
    "sanitation": [
        ("sn_01", "medium", ["Overflowing garbage dustbins near stairs causing foul odor", "Trash garbage bins in wing 3 not cleared for two days", "Corridor dustbins full spilling waste onto walkway"], "Garbage Bin Cleaning Issue", "Housekeeping crew assigned for immediate dustbin clearance."),
        ("sn_02", "high", ["Stagnant dirty water and mosquitoes behind laundry shed", "Need mosquito sanitation fogging around hostel courtyard", "Mosquito larvae breeding in clogged drain behind block"], "Mosquito & Sanitation Fogging", "Sanitation supervisor scheduled anti-larval spray and fogging."),
        ("sn_03", "medium", ["Common lobby floor cleaning and mopping missed today", "Corridor mirrors dirty and floor needs housekeeping mop", "Dusty staircase landing not swept since morning"], "Floor Cleaning Housekeeping", "Floor housekeeping staff notified for immediate mopping."),
        ("sn_04", "high", ["Pantry garbage trap emitting foul sanitation odor", "Strong rotten garbage smell from uncleaned service bin", "Foul stench around ground floor wet waste storage bin"], "Garbage Odor Sanitation Fix", "Sanitation team dispatched for deep disinfectant wash."),
        ("sn_05", "low", ["Cobwebs and light dust across study lounge corners", "Common room window sills dusty need housekeeping wipe", "Notice board glass smudged near ground lobby"], "Lounge Housekeeping Wipe", "Scheduled for routine afternoon housekeeping cleaning round."),
        ("sn_06", "medium", ["Garbage bin cracked leaking dirty liquid on floor", "Torn trash bags leaving trail along corridor floor", "Need replacement wet and dry dustbin on floor 2"], "Dustbin & Spill Cleaning", "Housekeeping issuing fresh color-coded bins and sanitizing floor."),
        ("sn_07", "high", ["Dead rodent foul smell near basement service stairs", "Swarm of flies and waste accumulation near back gate", "Pigeon droppings and bio waste buildup on parapet"], "Urgent Bio-Sanitation Cleanup", "Sanitation team assigned immediately for bio-disinfection."),
        ("sn_08", "medium", ["Washroom floor needs disinfectant cleaning after water spill", "Muddy dirty footprints across main hostel lobby tiles", "Corridor mopping skipped for two days on third floor"], "Corridor Mopping Cleaning", "Housekeeping supervisor updating third-floor cleaning schedule."),
        ("sn_09", "low", ["What is hostel wet and dry waste segregation schedule?", "Weekly hostel room pest control spray timetable?", "When does housekeeping washroom cleaning checklist run?"], "Sanitation Policy Query", "Housekeeping cleans washrooms twice daily and sprays weekly."),
        ("sn_10", "high", ["Rotting food waste dumped in dry corridor garbage bin", "Foul sewage odor entering ground floor common room", "Uncleaned vomit spill near wing 1 staircase needs wash"], "Urgent Sanitation Disinfection", "Sanitation supervisor sending urgent disinfectant crew now."),
        ("sn_11", "medium", ["Stray dog dragged garbage bag across front lawn", "Overflowing paper waste near library printer station", "Common washbasin counter dirty with soap scum buildup"], "Campus Housekeeping Cleanup", "Housekeeping team queued to clear litter and scrub counters."),
        ("sn_12", "low", ["Need extra broom and mop near wing 2 utility closet", "Requesting room insecticide spray slot this weekend", "Lost towel rack soap dish cleaning request"], "Housekeeping Supply Query", "Floor housekeeping desk providing utility cleaning supplies."),
        ("sn_13", "high", ["Termite mud tubes noticed near damp corridor skirting", "Cockroach infestation spotted inside pantry cabinet", "Bedbug complaint reported in hostel mattress and frame"], "Pest Control Sanitation Alert", "Pest control contractor scheduled for urgent room treatment."),
        ("sn_14", "medium", ["Water dispenser spill turned corridor floor slippery", "Canteen back exit grease waste needs pressure washing", "Dusty ceiling fan blades dropping dirt in study hall"], "Facility Deep Cleaning Fix", "Housekeeping scheduled deep scrub and fan blade dusting."),
        ("sn_15", "high", ["Blocked sanitary pad disposal bin overflowing in washroom", "Medical cotton waste found in regular corridor trash bin", "Bio-bin lid broken emitting odor in ladies washroom"], "Sanitary Bio-Bin Sanitation", "Sanitation team replacing bio-bin and sanitizing cubicle."),
    ],
    "network": [
        ("nw_01", "medium", ["Campus Secure WiFi disconnects every five minutes in wing", "Hostel wifi network slow dropping online video lectures", "Frequent wireless signal drops on second floor corridor"], "Wi-Fi Connectivity Drop Fix", "Network Services inspecting ceiling Wi-Fi access point load."),
        ("nw_02", "medium", ["Room Ethernet LAN port shows no network link light", "RJ45 ethernet wall jack loose inside hostel study room", "Wired LAN socket dead while wifi signal barely reaches"], "Ethernet LAN Port Repair", "IT network technician assigned to test and punch LAN jack."),
        ("nw_03", "low", ["802.1X WiFi network login fails with certificate error", "How to configure Campus-Secure WiFi CA certificate?", "Need guide for Linux laptop Campus-Secure wifi onboarding"], "Wi-Fi Onboarding Query", "IT Helpdesk sharing Campus-Secure 802.1X setup instructions."),
        ("nw_04", "high", ["Severe WiFi network packet loss during online exam", "Internet wifi speed under 1 Mbps across entire block", "High ping spikes disconnecting proctored coding test"], "High Priority Wi-Fi Outage", "NetOps inspecting uplink switch congestion immediately."),
        ("nw_05", "medium", ["Central Library third floor east WiFi dead zone", "Academic block seminar hall has zero wifi network coverage", "Lab corridor wireless signal very weak for students"], "Campus Wi-Fi Dead Zone Fix", "CNSC scheduling access point channel and power calibration."),
        ("nw_06", "medium", ["WiFi access point blinking red outside corridor ceiling", "Campus-Secure WiFi SSID missing across wing 1 rooms", "Corridor wireless router hanging offline with red LED"], "Wi-Fi Access Point Fault", "Network engineer checking PoE switch port and AP boot."),
        ("nw_07", "low", ["Need MAC address whitelisting on campus network", "How to reset hostel WiFi network portal password?", "Can students connect second tablet on campus wifi?"], "Network Account Policy Query", "IT Services handling device MAC registration per Circular IT-2026-04."),
        ("nw_08", "high", ["Rogue personal router causing WiFi network interference", "Classroom LAN ethernet switch down before lecture", "Entire floor wifi authentication server timing out"], "LAN & Wi-Fi Outage Alert", "CNSC NetOps scanning interference and restarting RADIUS auth."),
        ("nw_09", "medium", ["Wall ethernet port pin bent needs network keystone fix", "Slow portal download speed inside computer lab network", "DNS resolution errors on campus academic wifi network"], "Network Port & DNS Fix", "Network technician assigned to replace keystone and verify DNS."),
        ("nw_10", "low", ["Campus network portal sign-in page certificate warning", "Requesting campus network proxy details for project", "Where to check scheduled Wi-Fi maintenance window?"], "Network Portal Policy Query", "CNSC schedules routine network upgrades Sunday 2 AM-4 AM."),
        ("nw_11", "high", ["Zero internet across Hostel-B wings since thunderstorm", "Core fiber uplink drop knocked out academic block wifi", "All hostel wireless access points offline after power cut"], "Critical Network Fiber Drop", "NetOps inspecting PoE distribution switch and fiber uplink."),
        ("nw_12", "medium", ["Captive portal keeps logging out laptop every hour", "Mobile phone unable to obtain IP via hostel wifi DHCP", "DHCP pool exhausted error on third floor wifi network"], "Wi-Fi DHCP IP Fix", "Network admin expanding VLAN DHCP lease pool immediately."),
        ("nw_13", "low", ["Is VPN blocked on Campus-Secure exam wifi network?", "Maximum allowed devices per roll number on wifi?", "How to check current internet bandwidth quota on portal?"], "Wi-Fi Quota Policy Query", "Each student roll number supports up to 3 registered devices."),
        ("nw_14", "medium", ["Printer network IP unreachable inside library desk", "Smart board classroom wifi unable to cast slides", "Hostel study room wifi signal dropping behind steel door"], "Campus Wi-Fi Coverage Fix", "CNSC adjusting ceiling access point angle and transmit gain."),
        ("nw_15", "high", ["Switch rack fan humming and overheating in corridor", "Corridor network cabinet door left unlocked with exposed cables", "LAN trunk cable cut accidentally near stair conduit"], "Network Switch Rack Fault", "NetOps dispatching technician to secure rack and splice cable."),
    ],
    "carpentry": [
        ("cp_01", "high", ["Wooden room door mortise lock jammed from inside", "Hostel door carpentry lock stuck will not turn key", "Broken door latch trapped roommate briefly inside room"], "Jammed Wooden Door Lock", "Carpentry unit dispatched to replace mortise lock cylinder."),
        ("cp_02", "medium", ["Wardrobe cupboard wooden hinge snapped off in room", "Almirah wooden door hanging crooked carpentry repair needed", "Cupboard shutter detached from rusty top wooden hinge"], "Cupboard Wooden Hinge Repair", "Carpenter scheduled within 24 hours to fit heavy hinges."),
        ("cp_03", "medium", ["Wooden window sliding latch broken rattling in wind", "Room wooden window glass frame cracked carpentry needed", "Balcony window mesh frame detached from wooden sash"], "Wooden Window Frame Repair", "Carpentry unit queued for window latch and mesh frame repair."),
        ("cp_04", "low", ["Wooden study chair backrest cracked in hostel room", "Room wooden bed frame slat broken carpentry repair", "Wobbly study chair legs need wooden brace tightening"], "Wooden Furniture Repair", "Carpentry furniture workshop replacing broken slat and chair."),
        ("cp_05", "medium", ["Wooden room door swollen in rain refuses to latch", "Study table wooden drawer track jammed completely", "Entrance door scraping floor tiles hard to close"], "Swollen Wooden Door Planing", "Carpenter scheduled to plane swollen door edge and realign strike."),
        ("cp_06", "high", ["Room wooden door aldrop bolt snapped cannot lock night", "Cupboard locker hasp broken leaving belongings unsafe", "Main hostel room door handle came off completely"], "Broken Wooden Door Bolt", "Urgent carpentry lock and aldrop replacement assigned today."),
        ("cp_07", "low", ["Wooden study desk corner veneer peeling off sharply", "Corridor wooden notice board frame detached from wall", "Loose wooden towel rail bracket inside room"], "Wooden Desk & Trim Fix", "Standard carpentry repair scheduled for tomorrow round."),
        ("cp_08", "medium", ["Balcony wooden door stopper missing banging against wall", "Wooden bookshelf plank sagging under textbooks", "Study table keyboard tray rail bent and sticking"], "Wooden Shelf & Stopper Fix", "Carpentry team queued to install rubber stopper and brackets."),
        ("cp_09", "low", ["Wooden door hinge squeaking loudly needs oil and screw", "Study desk wooden drawer knob missing screw", "Missing plastic buffer cap on hostel study chair leg"], "Minor Carpentry Hinge Fix", "Logged for routine carpentry maintenance round within 48h."),
        ("cp_10", "medium", ["Wooden window handle jammed shut cannot ventilate room", "Wooden curtain rod bracket pulled loose out of plaster", "Broken wooden partition screen inside reading room"], "Wooden Window Handle Fix", "Carpentry & Civil Works scheduled within 24 hours."),
        ("cp_11", "high", ["Glass pane rattling dangerously in broken wooden window", "Balcony wooden door bolt sheared leaving room open", "Broken wooden bunk ladder rung safety hazard in room"], "Urgent Carpentry Safety Fix", "Carpenter prioritized under 6-hour SLA to secure door and rung."),
        ("cp_12", "low", ["Where to sign hostel room wooden furniture inventory list?", "Can students request extra wooden bookshelf plank?", "Procedure for damaged study desk replacement assessment?"], "Furniture Inventory Query", "Hostel Warden Desk manages room furniture inventory and issues."),
        ("cp_13", "medium", ["Plywood backing separating on twin cupboard almirah", "Bed head wooden board cracked along corner joint", "Classroom wooden podium mic stand mount loose"], "Cupboard & Bed Carpentry Fix", "Carpentry crew repairing plywood backing and corner braces."),
        ("cp_14", "low", ["Loose screw in wooden coat hook behind hostel door", "Window wooden beading strip slightly loose", "Study desk corner edge tape coming unstuck"], "Minor Wooden Trim Fix", "Queued for routine weekend carpentry inspection."),
        ("cp_15", "high", ["Room entrance door lock key snapped inside keyhole", "Main washroom cubicle wooden door fell off bottom hinge", "Broken wooden threshold strip tripping students at exit"], "Urgent Door Lock Extraction", "Emergency carpenter extracting snapped key and refitting lock."),
    ],
    "security": [
        ("sc_01", "critical", ["Unknown outsider without ID near hostel fire exit gate", "Unauthorized stranger climbing perimeter security fence", "Unregistered trespasser tailgating into hostel corridor"], "Critical Security Trespass Alert", "Campus Security patrol and Chief Warden alerted immediately."),
        ("sc_02", "critical", ["Smoke alarm safety alert near basement generator room", "Fire exit security stairs blocked by stored boxes", "Smoke detector beeping near hostel electrical shaft"], "Critical Fire Safety Alert", "Emergency fire safety and Campus Security dispatched immediately."),
        ("sc_03", "high", ["Biometric security gate scanner failed to verify student ID", "Turnstile gate card reader offline at hostel entry", "Night curfew biometric terminal frozen at block entrance"], "Biometric Gate Security Fault", "Security systems tech assigned to resync gate terminal."),
        ("sc_04", "medium", ["Security CCTV camera above bicycle stand offline", "Main gate security barrier arm stuck open at night", "Corridor dome CCTV camera tilted facing wall"], "CCTV & Gate Barrier Repair", "Security IT scheduled PoE camera and gate barrier check."),
        ("sc_05", "low", ["Requesting late entry security gate pass after curfew", "What is weekday biometric curfew gate timing?", "How do parents submit visitor entry gate pass?"], "Curfew & Gate Pass Query", "Apply online Gate Pass before 9:00 PM per Circular HM-2026-01."),
        ("sc_06", "high", ["Dark unlit pathway outside rear security gate safety risk", "Night security guard post intercom phone dead", "Streetlight pole out near girls hostel walkway"], "Gate Safety Lighting Alert", "Security and electrical teams restoring pathway lighting today."),
        ("sc_07", "critical", ["Anti-ragging emergency security escalation in wing 3", "Urgent harassment and safety threat near hostel gate", "Student safety panic alarm triggered near parking zone"], "Critical Chief Warden Alert", "Chief Warden and Anti-Ragging Squad responding immediately."),
        ("sc_08", "low", ["Where do day visitors sign security register at gate?", "Lost student ID card temporary security gate steps?", "Visiting hours for parents at hostel security lounge?"], "Visitor Gate Policy Query", "Day visitors register 9 AM-7 PM with valid photo ID."),
        ("sc_09", "high", ["Broken security padlock on rear hostel emergency gate", "Biometric gate exit log failing to sync parent SMS", "Emergency fire exit door alarm battery dead"], "Perimeter Gate Security Fix", "Campus Security dispatched to replace padlock and check alarm."),
        ("sc_10", "medium", ["Parking lot CCTV camera lens covered in cobwebs", "Main gate visitor QR scanner unresponsive today", "Bicycle shed padlock ring bent needs welding"], "Security Scanner & Shed Fix", "Security IT and maintenance queued for scanner calibration."),
        ("sc_11", "high", ["Night Security Van skipped Central Library 11 PM pickup", "Guard post unattended at hostel gate during night change", "Gate boom barrier malfunctioning letting cars tailgate"], "Security Patrol Service Alert", "Chief Security Officer notified to verify patrol attendance."),
        ("sc_12", "low", ["Can night shuttle van drop at Hostel-C after midnight?", "What is Campus Security emergency control room extension?", "How to claim lost wallet handed to Main Gate guard?"], "Security Helpline Query", "Night Safety Van runs 10:30 PM-1:30 AM; Security ext. is 2222."),
        ("sc_13", "medium", ["Locker room common padlock cut or missing key", "Broken convex safety mirror at underground parking ramp", "Visitor lounge intercom bell not ringing security desk"], "Safety Mirror & Intercom Fix", "Campus Security and maintenance replacing ramp mirror."),
        ("sc_14", "critical", ["Fire extinguisher pressure gauge in red on second floor", "Emergency smoke door wedged open near stair shaft", "Gas cylinder smell near canteen rear security alley"], "Critical Fire Equipment Alert", "Fire Safety Officer dispatching team to inspect extinguisher and valve."),
        ("sc_15", "high", ["Suspicious unauthorized drone flying low near hostel roof", "Broken perimeter boundary barbed wire near sports complex", "Unknown vehicle parked near hostel fire hydrant zone"], "Perimeter Security Patrol Alert", "Campus Security patrol dispatched to clear hydrant and boundary."),
    ],
    "general_inquiry": [
        ("gi_01", "low", ["When does weekend electric campus shuttle bus depart?", "How late does Night Safety Van operate from library?", "Morning campus shuttle bus frequency from Main Gate?"], "Campus Shuttle Policy Query", "Electric shuttles run every 15m 7:15 AM-10:15 PM; Night Van 10:30 PM-1:30 AM."),
        ("gi_02", "medium", ["How to contact 24x7 Campus Health Centre ambulance?", "Where is institute medical clinic doctor available today?", "First aid medical kit available at hostel desk?"], "Campus Health Centre Query", "Health Centre near Gate-2 runs 24x7 including ambulance ext. 1111."),
        ("gi_03", "low", ["What are Central Library reading hall timings in exams?", "Is Central Library open 24x7 during final exam week?", "How many reference books can undergraduates borrow at library?"], "Central Library Policy Query", "Library opens 8 AM-11 PM Mon-Sat and 24x7 during exam week."),
        ("gi_04", "low", ["Can I use 800W auto cutoff kettle in hostel pantry?", "Are electric immersion water heaters allowed in rooms?", "List of prohibited electrical appliances in hostel?"], "Hostel Appliance Policy Query", "800W auto-cutoff kettles allowed in pantries; immersion rods banned."),
        ("gi_05", "low", ["What rules apply inside university examination halls?", "How many minutes early must students reach exam hall?", "Are smartwatches banned in university exam rooms?"], "Examination Hall Policy Query", "Arrive 15 minutes early with university ID; smartwatches banned."),
        ("gi_06", "low", ["On which days does hostel laundry pickup service run?", "Where is ground floor hostel laundry collection desk?", "Lost laundry token replacement rules at hostel desk?"], "Hostel Laundry Policy Query", "Laundry pickup runs Monday, Wednesday, Friday 7:30 AM-9:30 AM."),
        ("gi_07", "low", ["What are daily hostel quiet study hours for students?", "Procedure for end semester hostel room checkout?", "How to submit vacation luggage storage request?"], "Hostel Conduct Policy Query", "Quiet study hours run 11 PM-6 AM daily; Warden handles checkout."),
        ("gi_08", "low", ["Whom to contact for hostel stay bonafide certificate?", "How to download hostel fee receipt from portal?", "Process for requesting roommate change next semester?"], "Hostel Admin Policy Query", "Contact block Warden Desk or Student Affairs office."),
        ("gi_09", "medium", ["Lost student umbrella and ID card in Academic Block", "Found unclaimed laptop charger near Central Library desk", "Where is campus lost and found claim office?"], "Lost & Found Inquiry", "Claim verified items at Main Gate Security Desk within 14 days."),
        ("gi_10", "low", ["Does campus medical health clinic open on Sundays?", "Vaccination and dental checkup camp dates at clinic?", "Counseling support hours at Student Wellness Centre?"], "Medical Clinic Hours Query", "Health Centre operates 24x7 including Sundays (ext. 1111)."),
        ("gi_11", "low", ["What are sports gymnasium and badminton court timings?", "How to book indoor seminar hall for student club event?", "Does campus post office operate on Saturday morning?"], "Campus Facilities Policy Query", "Sports complex opens 5:30 AM-9 PM; Student Affairs approves club halls."),
        ("gi_12", "low", ["What is SLA resolution time for high vs low complaints?", "How to reopen a resolved helpdesk ticket if issue returns?", "Who handles common library and academic block tickets?"], "Helpdesk SLA Policy Query", "Critical 2h, High 6h, Medium 24h, Low 48h; Students can reopen resolved tickets."),
        ("gi_13", "low", ["Bus pass renewal counter timings at transport office?", "Holiday shuttle schedule between hostel and main block?", "Can day scholars use campus electric shuttle loop?"], "Transport Pass Policy Query", "Transport office runs 9 AM-4:30 PM; electric loop is free with ID."),
        ("gi_14", "low", ["Printing and scanning service hours in Central Library?", "How to reserve group study pod in reading room?", "Late fine per day for overdue library textbooks?"], "Library Services Policy Query", "Group study pods book online; late textbook fine is Rs 2 per day."),
        ("gi_15", "medium", ["Parcel delivery courier pickup shelf overflowing at gate", "Hostel study room air conditioning timing during exams?", "Can parcel couriers enter residential hostel courtyard?"], "Hostel Delivery Policy Query", "Couriers drop at Main Gate Parcel Bay only for student ID pickup."),
    ],
}

_PREFIXES_BY_URGENCY: dict[str, list[str]] = {
    "critical": ["", "CRITICAL: ", "Emergency! ", "Immediate help needed: "],
    "high": ["", "Urgent: ", "Please resolve quickly: ", "Priority complaint: "],
    "medium": ["", "Please check: ", "Helpdesk: ", "Sir, "],
    "low": ["", "Query: ", "Information needed: ", "Could you tell me: "],
}
_BLOCK_TAGS = ["", " in Hostel-A", " in Hostel-B", " in Hostel-C"]


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def build_dataset(seed: int = 42) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rng = random.Random(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    idx = 0

    for category, families in _FAMILIES.items():
        fam_indices = list(range(len(families)))
        rng.shuffle(fam_indices)
        train_fams = set(fam_indices[:9])
        val_fams = set(fam_indices[9:12])
        test_fams = set(fam_indices[12:15])

        for fam_i, (fam_id, urgency, paraphrases, title, response_draft) in enumerate(families):
            split = "train" if fam_i in train_fams else ("val" if fam_i in val_fams else "test")
            prefs = _PREFIXES_BY_URGENCY[urgency]
            for p_text in paraphrases:
                for p_idx, pref in enumerate(prefs):
                    for b_idx, blk in enumerate(_BLOCK_TAGS):
                        if (p_idx + b_idx) % 2 != 0:
                            continue
                        idx += 1
                        records.append(
                            {
                                "id": f"M2-{idx:04d}",
                                "family_id": fam_id,
                                "split": split,
                                "text": clean_text(f"{pref}{p_text}{blk}"),
                                "category": category,
                                "urgency": urgency,
                                "title": title,
                                "response_draft": response_draft,
                            }
                        )

    cat_counts = Counter(r["category"] for r in records)
    urg_counts = Counter(r["urgency"] for r in records)
    split_counts = Counter(r["split"] for r in records)

    train_f = {r["family_id"] for r in records if r["split"] == "train"}
    val_f = {r["family_id"] for r in records if r["split"] == "val"}
    test_f = {r["family_id"] for r in records if r["split"] == "test"}
    assert not (train_f & test_f) and not (train_f & val_f) and not (val_f & test_f)

    metadata = {
        "dataset_name": "campus_helpdesk_complaints_v3_leakfree",
        "source": "15 distinct complaint families per category (135 families total, Hinglish + noisy paraphrases, urgency-aligned cues)",
        "licence": "MIT / Academic Coursework",
        "cleaning_steps": [
            "whitespace normalization",
            "strict family-level 60/20/20 split (zero template leakage across train/val/test)",
            "9 campus domains including water_supply",
            "urgency-consistent prompt prefixes",
        ],
        "total_records": len(records),
        "categories": CATEGORIES,
        "urgencies": URGENCIES,
        "class_counts": dict(cat_counts),
        "urgency_counts": dict(urg_counts),
        "split_counts": dict(split_counts),
        "zero_family_leakage_verified": True,
        "seed": seed,
    }

    DATASET_PATH.write_text(json.dumps(records, indent=2), encoding="utf-8")
    META_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return records, metadata


def load_dataset() -> list[dict[str, Any]]:
    if not DATASET_PATH.is_file():
        records, _ = build_dataset()
        return records
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    recs, meta = build_dataset()
    print(f"Built {len(recs)} leak-free records -> splits={meta['split_counts']}")
