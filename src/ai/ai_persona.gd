class_name AiPersona
extends RefCounted
## How a driver behaves (values 0..1, see docs/STORY.md). The difficulty of the
## game scales skill and error rate.

const DEFAULT_SKILL: Dictionary = {"easy": 0.35, "medium": 0.68, "hard": 0.95}
const SKILL_FACTOR: Dictionary = {"easy": 0.88, "medium": 1.0, "hard": 1.06}
const ERROR_FACTOR: Dictionary = {"easy": 1.6, "medium": 1.0, "hard": 0.6}

var skill: float = 0.68
var aggression: float = 0.4
var late_braking: float = 0.5
var line: float = 0.8
var error_rate: float = 0.05
## "", careful, drifter, rammer, late, clean, blocker or pusher.
var trait_name: String = ""
var team: String = ""


## `data` is an entry of data/events/drivers.json, or empty for a nameless one.
static func make(data: Dictionary, difficulty: String) -> AiPersona:
	var persona := AiPersona.new()
	if data.is_empty():
		persona.skill = DEFAULT_SKILL.get(difficulty, 0.68)
		return persona
	persona.skill = clampf(float(data["skill"]) * float(SKILL_FACTOR.get(difficulty, 1.0)), 0.0, 1.0)
	persona.aggression = float(data["aggression"])
	persona.late_braking = float(data["late_braking"])
	persona.line = float(data["line"])
	persona.error_rate = clampf(float(data["error_rate"]) * float(ERROR_FACTOR.get(difficulty, 1.0)), 0.0, 1.0)
	persona.trait_name = str(data.get("trait", ""))
	persona.team = str(data.get("team", ""))
	return persona


## Share of the car's grip and power the driver dares to use.
func pace() -> float:
	return 0.73 + 0.27 * skill
