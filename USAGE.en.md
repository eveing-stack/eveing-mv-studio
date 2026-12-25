# Usage and Codex invocation

English | [中文](USAGE.md)

## Prepare

Provide artist photos you may use, accurate names and roles, music, references, and an output location. State the aspect ratio, duration, intended use, style, and whether you want a storyboard, selected shots, or a finished video. Gender, appearance and presentation should follow the supplied materials and user's direction, without assuming a standard style for any group.

Specify permitted tools, available models, budget and whether assets may be sent to external services. Ensure you have the necessary rights to the photos, likenesses, music and references. Analyze reference works without copying protected people, branding or other protected content.

## Invoke in Codex

```text
Use $eveing-mv-studio to review this project and create a 40-second
vertical storyboard. Do not generate video or upload the assets yet.
```

```text
Use $eveing-mv-studio to produce an opening MV for this artist group.
Source and output directory: <actual path>; aspect ratio: <ratio>;
duration: <duration>; permitted tools: <tools>; budget: <limit>.
Preserve source files, generated footage, the project and review notes.
```

Replace placeholders with real details. In supported Codex environments, matching requests may also trigger the skill automatically. Invocation does not grant additional permissions.

## Execution standards

- Inspect the current request, project and existing versions. Preserve originals and stop at planning when that is what the user requests.
- Distinguish source assets, generated footage, candidates and final selections.
- Use only tools and compute authorized for the current task. Follow current permissions for paid actions, external uploads, overwrites and publishing; prior project approval does not carry over automatically.
- Do not interfere with other processes or queues. Check the instance, workflow and resources before running local models; report specific failures.
- Use source photos as the identity reference. Face similarity is a screening aid, not proof of identity or likeness; when models are unavailable, review visually and disclose limitations.
- Verify actual deliverables and identify untested aspects. Technical checks, venue playback and human approval are distinct.
- Follow the user's language, creative direction and workflow. Example settings are not universal defaults.

Commands in the detailed references target assistants and must be adapted to the environment. A queued or generated file is not necessarily a reviewed deliverable.