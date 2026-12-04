"""Ready-made sample study material used as a fallback when Gemini is unavailable."""

SAMPLE_STUDY_MATERIAL = {
    "summary": (
        "Chemical equilibrium occurs in a reversible reaction when the rate of the forward reaction "
        "equals the rate of the reverse reaction, resulting in constant macroscopic concentrations of "
        "reactants and products. At equilibrium, the reaction has not stopped; rather, both forward "
        "and reverse processes continue at equal rates (dynamic equilibrium). The equilibrium constant "
        "Kc expresses the ratio of product concentrations to reactant concentrations, each raised to "
        "its stoichiometric coefficient, and depends only on temperature. According to Le Chatelier's "
        "principle, if a system at equilibrium is disturbed by a change in concentration, pressure, or "
        "temperature, the equilibrium shifts in the direction that opposes the disturbance."
    ),
    "key_terms": [
        {
            "term": "Dynamic Equilibrium",
            "meaning": "State where forward and reverse reaction rates are equal and concentrations stay constant.",
        },
        {
            "term": "Equilibrium Constant (Kc)",
            "meaning": "For aA + bB <-> cC + dD, Kc = ([C]^c [D]^d) / ([A]^a [B]^b); varies only with temperature.",
        },
        {
            "term": "Kp and Kc Relationship",
            "meaning": "Kp = Kc (RT)^dn, where dn = (moles of gaseous products) - (moles of gaseous reactants).",
        },
        {
            "term": "Reaction Quotient (Q)",
            "meaning": "Same form as K at any moment; Q < K shifts forward, Q > K shifts reverse, Q = K at equilibrium.",
        },
        {
            "term": "Le Chatelier's Principle",
            "meaning": "A system at equilibrium shifts to counteract an applied stress in concentration, pressure, or temperature.",
        },
        {
            "term": "Effect of a Catalyst",
            "meaning": "Increases both forward and reverse rates equally; speeds up reaching equilibrium without changing K.",
        },
    ],
    "quiz": [
        {
            "question": "Which condition always holds true at chemical equilibrium?",
            "options": [
                "Concentrations of reactants and products are equal",
                "Forward and reverse reaction rates are equal",
                "The forward reaction has completely stopped",
                "The equilibrium constant Kc equals 1",
            ],
            "answer": "Forward and reverse reaction rates are equal",
            "topic": "Dynamic Equilibrium",
        },
        {
            "question": "Which change alters the numerical value of the equilibrium constant Kc?",
            "options": [
                "Adding a catalyst",
                "Increasing total pressure",
                "Changing the temperature",
                "Adding more reactant",
            ],
            "answer": "Changing the temperature",
            "topic": "Equilibrium Constant",
        },
        {
            "question": "If the reaction quotient Q is greater than K (Q > K), how does the system proceed to reach equilibrium?",
            "options": [
                "Shifts toward products (forward direction)",
                "Shifts toward reactants (reverse direction)",
                "Remains unchanged because it is already at equilibrium",
                "Doubles the value of K",
            ],
            "answer": "Shifts toward reactants (reverse direction)",
            "topic": "Reaction Quotient",
        },
        {
            "question": "For N2(g) + 3H2(g) <-> 2NH3(g) (exothermic), increasing pressure at constant temperature will:",
            "options": [
                "Shift equilibrium toward N2 and H2",
                "Shift equilibrium toward NH3",
                "Have no effect on equilibrium position",
                "Decrease the value of Kp",
            ],
            "answer": "Shift equilibrium toward NH3",
            "topic": "Le Chatelier's Principle",
        },
        {
            "question": "What is the effect of adding a catalyst to a reversible reaction at equilibrium?",
            "options": [
                "Increases Kc by lowering activation energy",
                "Increases the yield of products",
                "Helps reach equilibrium faster without changing equilibrium composition",
                "Slows down the reverse reaction only",
            ],
            "answer": "Helps reach equilibrium faster without changing equilibrium composition",
            "topic": "Catalysis",
        },
    ],
    "practice_questions": [],
    "quiz_error": None,
    "is_sample": True,
}

SAMPLE_PYQS = {
    "title": "Chemical Equilibrium — Exam Pattern Question Paper",
    "exam_focus": (
        "High-yield board and competitive exam questions covering dynamic equilibrium, "
        "Kc/Kp relationships, reaction quotient (Q), and Le Chatelier's principle."
    ),
    "questions": [
        {
            "section": "1-Mark / Objective",
            "pattern": "Board Exam Pattern",
            "question": "State the condition under which a reversible reaction attains dynamic equilibrium.",
            "solution": "Dynamic equilibrium is attained when the rate of the forward reaction equals the rate of the reverse reaction.",
        },
        {
            "section": "2-Mark / Short Answer",
            "pattern": "Board Exam Pattern",
            "question": "Write the relationship between Kp and Kc for a gaseous reversible reaction and define each term.",
            "solution": "Kp = Kc (RT)^dn, where R is the universal gas constant, T is absolute temperature in Kelvin, and dn = (moles of gaseous products) - (moles of gaseous reactants).",
        },
        {
            "section": "3-Mark / Application",
            "pattern": "High-Yield Exam Question",
            "question": "Explain how the reaction quotient Q is used to predict the direction of a reversible reaction.",
            "solution": "If Q < Kc, the reaction proceeds in the forward direction; if Q > Kc, it proceeds in the reverse direction; if Q = Kc, the system is at equilibrium.",
        },
        {
            "section": "3-Mark / Conceptual",
            "pattern": "Board Exam Pattern",
            "question": "For the exothermic synthesis of ammonia N2(g) + 3H2(g) <-> 2NH3(g), predict the effect of increasing pressure and decreasing temperature.",
            "solution": "Increasing pressure shifts equilibrium toward NH3 (fewer moles of gas: 4 -> 2). Decreasing temperature shifts equilibrium toward NH3 because the forward reaction is exothermic.",
        },
        {
            "section": "5-Mark / Long Answer",
            "pattern": "Board Exam Pattern",
            "question": "Why does a catalyst not alter the equilibrium constant Kc, and why are pure solids and liquids omitted from the Kc expression?",
            "solution": "A catalyst lowers activation energy equally for both forward and reverse reactions, so both rates increase equally and Kc remains unchanged. Pure solids and liquids have constant molar concentrations (activity = 1), so they are omitted from Kc.",
        },
    ],
}
