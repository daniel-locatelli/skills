---
summary: "what an LLM needs to act on a building: definitions, not a shared model"
---

# 03. Representation

## Definitions before models

A shared data model for buildings has been proposed many times, and none has held across tools [@zot:QK3M8T2A]. Each tool keeps the model it needs and translates at its boundary, so the shared model becomes one more format to translate. This chapter takes the opposite position: what a language model needs in order to act on a building is a set of reliable definitions, not a shared model.

A definition fixes what a term means and how it is checked. For a glued plate joint, it names the parts that meet, the faces that are glued and the pressure the glue line needs while it cures [@zot:M5C9V3RE, p. 12]. A model built by any tool can then be tested against the definition, whatever its internal structure.

The difference matters for checking. A shared model has to be complete before anything can be checked, whereas a definition can be checked as soon as the parts it names exist. The checker described in Chapter 5 relies on this property.

## Infrastructure

### Feeds

- notes
