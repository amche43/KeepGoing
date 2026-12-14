const KG_LIBRARY_EN = [
  {
    "name": "Features",
    "desc": "Plan and implement a change, then verify acceptance criteria.",
    "example": "Add undo to batch renaming.",
    "first": "Read the relevant code. List acceptance criteria, affected files and a minimal plan. Do not modify files yet.",
    "write": 1,
    "steps": [
      [
        "Implement the plan with minimal changes. Preserve existing edits and report outstanding work.",
        true
      ],
      [
        "Run relevant checks and report evidence and anything not tested.",
        false
      ],
      [
        "Summarize changes, risks and verification steps.",
        false
      ]
    ]
  },
  {
    "name": "Bug fix",
    "desc": "Reproduce, isolate, repair and verify.",
    "example": "Find why an empty export fails.",
    "first": "Describe reproduction steps and expected results. Identify likely causes without changing code.",
    "write": 1,
    "steps": [
      [
        "Apply a minimal fix for the confirmed cause. Preserve unrelated changes.",
        true
      ],
      [
        "Rerun the reproduction and regression checks. Report actual results.",
        false
      ],
      [
        "Summarize the cause, fix and remaining risks.",
        false
      ]
    ]
  },
  {
    "name": "Code review",
    "desc": "Check correctness and prioritize findings.",
    "example": "Review the current changes.",
    "first": "Inspect the changes without modifying files. Identify affected components and behavior.",
    "write": 0,
    "steps": [
      [
        "Rank findings by severity. Cite file locations, impact and reproduction steps.",
        false
      ],
      [
        "Review the findings for false positives and list missing tests.",
        false
      ]
    ]
  },
  {
    "name": "Research",
    "desc": "Plan, compare evidence and summarize.",
    "example": "Compare local storage options for desktop utilities.",
    "first": "Define the question, scope, evidence standards and research plan.",
    "write": 0,
    "steps": [
      [
        "Gather verifiable evidence, cite sources and identify missing information.",
        true
      ],
      [
        "Compare alternatives against the same criteria. Include counterexamples.",
        false
      ],
      [
        "Write a concise synthesis with references, assumptions and uncertainties.",
        false
      ]
    ]
  },
  {
    "name": "Writing",
    "desc": "Outline, draft and revise.",
    "example": "Explain version control to a beginner.",
    "first": "Define audience and purpose. Propose a title, sections and examples. Do not draft yet.",
    "write": 0,
    "steps": [
      [
        "Write the first draft from the outline. Use concrete examples and do not invent data or quotations.",
        true
      ],
      [
        "Review logic, repetition, facts and terminology. List changes.",
        false
      ],
      [
        "Apply the edits and provide a complete draft. List facts still needing verification.",
        false
      ]
    ]
  },
  {
    "name": "Regression",
    "desc": "Define scope and check the fix.",
    "example": "Verify export recovery after reconnecting.",
    "first": "List success, error and boundary cases. Separate feasible and unavailable checks.",
    "write": 0,
    "steps": [
      [
        "Run authorized non-destructive checks and list actual results and skipped checks. Do not change code.",
        true
      ],
      [
        "Report evidence, failure causes and next steps by scenario. Never mark skipped checks as passed.",
        false
      ]
    ]
  },
  {
    "name": "Release",
    "desc": "Review changes and documentation without publishing.",
    "example": "Review the desktop preview for release.",
    "first": "Read version numbers, changes, dependencies and public file lists. Report inconsistencies or privacy risks without exposing sensitive data.",
    "write": 0,
    "steps": [
      [
        "Compare documentation with tested, simulated and untested behavior. Do not publish or upload.",
        false
      ],
      [
        "Draft release notes and a pre-release checklist. Identify blockers and wait for manual release.",
        true
      ]
    ]
  }
]
