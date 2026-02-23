import os
import re
import time
import math
from flask import Flask, render_template, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import google.generativeai as genai
import PIL.Image
import sympy as sp
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations, implicit_multiplication_application
)
from datetime import datetime

# ============================================================
# APP SETUP
# ============================================================
app = Flask(__name__, template_folder='../frontend/templates')
# Read from environment variable (set in Docker/docker-compose);
# falls back to hardcoded value for local development.
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'ec2dcf3d6131e1929d4f3bc32377b99930849e39b360b3b1b')

# ============================================================
# DATABASE CONFIG
# ============================================================
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Docker: use DATABASE_PATH env var pointing to a persistent volume.
# Local: fall back to project directory.
DB_PATH = os.environ.get('DATABASE_PATH', os.path.join(BASE_DIR, 'database.db'))

# Normalise Windows paths for SQLAlchemy
if os.name == 'nt':
    DB_PATH = DB_PATH.replace('\\', '/')

app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'connect_args': {'check_same_thread': False}}

db = SQLAlchemy(app)

# ============================================================
# GOOGLE GEMINI AI CONFIG
# ============================================================
# Read from environment variable (set in docker-compose .env file)
GOOGLE_API_KEY = os.environ.get('GOOGLE_API_KEY', 'AIzaSyDIlj3qrFoBy8JybmlVK4PuOuBfWXJjMNI')

ai_available = False
model = None

# --- AI SETUP ---
# We configure the model WITHOUT a test ping.
# A test ping wastes quota and can fail due to rate limits at startup,
# which would incorrectly mark AI as unavailable for the entire session.
# Actual request failures are handled gracefully inside the route.
AI_MODEL_NAMES = [
    'gemini-1.5-flash',
    'gemini-2.0-flash',
    'gemini-1.5-flash-latest',
    'gemini-1.5-pro',
    'gemini-pro',
]

try:
    genai.configure(api_key=GOOGLE_API_KEY)
    # Pick the first model name that can be instantiated (no test call)
    for model_name in AI_MODEL_NAMES:
        try:
            model = genai.GenerativeModel(model_name)
            ai_available = True          # assume available until proven otherwise
            print(f"✅ AI Model configured: {model_name}")
            break
        except Exception as e:
            print(f"  Model {model_name} not found: {e}")
            continue
    if not ai_available:
        print("⚠️ No Gemini model could be configured.")
except Exception as e:
    print(f"⚠️ AI Config Error: {e}")


# ============================================================
# DATABASE MODELS
# ============================================================

class User(db.Model):
    """User account model."""
    __tablename__ = 'users'
    id               = db.Column(db.Integer, primary_key=True)
    username         = db.Column(db.String(80), nullable=False)
    email            = db.Column(db.String(120), unique=True, nullable=False)
    password         = db.Column(db.String(200), nullable=False)
    age              = db.Column(db.String(10))
    education_type   = db.Column(db.String(50))
    education_details = db.Column(db.Text)
    # profile_pic intentionally omitted — add only if you run a fresh DB migration

    # Relationship: user has many calc history records
    calc_history = db.relationship('CalcHistory', backref='user', lazy=True,
                                   cascade="all, delete-orphan")


class CalcHistory(db.Model):
    """Stores calculator history per user in the database."""
    __tablename__ = 'calc_history'
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    expression = db.Column(db.String(500), nullable=False)
    result     = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# Create all tables (safe for existing DBs — only adds NEW tables, won't alter columns)
with app.app_context():
    try:
        db.create_all()
        print("✅ Database tables verified.")
    except Exception as db_err:
        print(f"⚠️ DB init warning: {db_err}")


# ============================================================
# HELPER: SAFE MATH EVALUATOR  (No eval, No AI)
# ============================================================

# Allowed symbols for calculator expressions — blocks code injection
SAFE_PATTERN = re.compile(r'^[0-9\s\+\-\*\/\(\)\.\^eE,a-zA-Z_]+$')

def safe_eval_expression(expr: str):
    """
    Evaluate a math expression safely using sympy.
    Supports: +, -, *, /, **, sqrt, sin, cos, tan, log, ln, pi, e
    Returns (result_string, error_string)
    """
    # Reject obviously unsafe input
    if not expr or len(expr) > 200:
        return None, "Expression too long or empty."

    if not SAFE_PATTERN.match(expr):
        return None, "Invalid characters in expression."

    # Block code-execution keywords
    blocked = ['import', 'exec', 'eval', 'open', 'os', 'sys', '__']
    for word in blocked:
        if word in expr.lower():
            return None, "Blocked expression."

    try:
        # Normalise common inputs
        clean = expr.strip()
        clean = clean.replace('^', '**')          # ^ -> power
        clean = clean.replace('√', 'sqrt')
        clean = re.sub(r'\bpi\b', 'pi', clean)   # keep pi symbol

        transformations = (
            standard_transformations + (implicit_multiplication_application,)
        )

        # Safe namespace: only math functions, no builtins
        local_dict = {
            'sqrt': sp.sqrt,
            'sin':  lambda x: sp.sin(sp.rad(x)),   # degrees by default
            'cos':  lambda x: sp.cos(sp.rad(x)),
            'tan':  lambda x: sp.tan(sp.rad(x)),
            'log':  lambda x: sp.log(x, 10),   # log base-10
            'ln':   sp.ln,
            'pi':   sp.pi,
            'e':    sp.E,
            'abs':  sp.Abs,
        }

        result = parse_expr(clean, local_dict=local_dict,
                            transformations=transformations)

        # Evaluate to float
        numerical = float(result.evalf())

        # Format nicely
        if numerical == int(numerical):
            return str(int(numerical)), None
        else:
            return str(round(numerical, 8)).rstrip('0'), None

    except ZeroDivisionError:
        return None, "Division by zero."
    except Exception as ex:
        return None, f"Cannot evaluate: {str(ex)}"


# ============================================================
# PART 1: AI SOLVER — Strict Step-by-Step Format
# ============================================================

SOLVER_PROMPT_TEMPLATE = """You are a math tutor. Answer ONLY in this EXACT format with NO extra text before or after:

Step 1:
[First step here]

Step 2:
[Second step here]

Step 3:
[Third step here — add more steps only if needed]

Final Answer:
[The final answer clearly stated]

Rules:
- NO markdown (no **, no ##)
- NO long theory paragraphs
- Keep each step SHORT and CLEAR
- Minimum steps needed, maximum clarity
- If it is a simple arithmetic question, still show the working in steps

Question: {problem}
"""

EXPLAIN_PROMPT_TEMPLATE = """You are a math tutor explaining a solved problem.
The problem was: {problem}
The answer is: {answer}

Explain the solution in this EXACT format:

Step 1:
[First step]

Step 2:
[Second step]

Step 3:
[More steps if needed]

Final Answer:
{answer}

Rules:
- NO markdown (no **, no ##)
- Keep each step SHORT and SIMPLE
- No long theory — just the working
"""


# ============================================================
# BUILT-IN KNOWLEDGE BASE — fallback when AI is unavailable
# Format matches AI output exactly so the frontend renders it identically
# ============================================================
KNOWLEDGE_BASE = [
    {
        "keywords": ["triangle", "types of triangle"],
        "answer": "Step 1:\nA triangle is a polygon with 3 sides, 3 angles, and 3 vertices.\n\nStep 2:\nTypes by SIDES:\n- Equilateral: all 3 sides equal, all angles = 60 degrees\n- Isosceles: 2 sides equal\n- Scalene: all 3 sides different\n\nStep 3:\nTypes by ANGLES:\n- Acute: all angles < 90 degrees\n- Right: one angle = 90 degrees\n- Obtuse: one angle > 90 degrees\n\nFinal Answer:\nA triangle has 3 sides. Sum of interior angles = 180 degrees. Area = half x base x height."
    },
    {
        "keywords": ["pythagorean", "pythagoras", "hypotenuse"],
        "answer": "Step 1:\nThe Pythagorean Theorem applies to right-angled triangles only.\n\nStep 2:\nFormula: a squared + b squared = c squared\nWhere c is the hypotenuse (longest side, opposite the right angle).\n\nStep 3:\nExample: a=3, b=4\nc squared = 9 + 16 = 25\nc = 5\n\nFinal Answer:\na^2 + b^2 = c^2. Hypotenuse c = sqrt(a^2 + b^2)."
    },
    {
        "keywords": ["quadratic", "quadratic formula"],
        "answer": "Step 1:\nA quadratic equation has the form: ax^2 + bx + c = 0\n\nStep 2:\nUse the Quadratic Formula:\nx = (-b +/- sqrt(b^2 - 4ac)) / (2a)\n\nStep 3:\nThe discriminant D = b^2 - 4ac:\n- D > 0: two real roots\n- D = 0: one real root\n- D < 0: no real roots\n\nFinal Answer:\nx = (-b +/- sqrt(b^2 - 4ac)) / (2a)"
    },
    {
        "keywords": ["derivative", "differentiation", "differentiate"],
        "answer": "Step 1:\nDifferentiation finds the rate of change (slope) of a function.\n\nStep 2:\nKey rules:\n- Power rule: d/dx(x^n) = n*x^(n-1)\n- Constant: d/dx(c) = 0\n- Sum rule: d/dx(f+g) = f' + g'\n\nStep 3:\nProduct rule: d/dx(uv) = u'v + uv'\nChain rule: d/dx(f(g(x))) = f'(g(x)) * g'(x)\n\nFinal Answer:\nFor f(x) = x^n, the derivative f'(x) = n*x^(n-1)."
    },
    {
        "keywords": ["integral", "integration", "antiderivative"],
        "answer": "Step 1:\nIntegration is the reverse of differentiation — it finds the area under a curve.\n\nStep 2:\nKey rules:\n- Power rule: integral of x^n dx = x^(n+1)/(n+1) + C\n- Constant: integral of c dx = cx + C\n- integral of e^x dx = e^x + C\n\nStep 3:\nAlways add the constant C for indefinite integrals.\nFor definite integrals from a to b, evaluate F(b) - F(a).\n\nFinal Answer:\nIntegral of x^n dx = x^(n+1)/(n+1) + C."
    },
    {
        "keywords": ["circle", "area of circle", "circumference"],
        "answer": "Step 1:\nA circle is defined by all points at equal distance (radius r) from a center.\n\nStep 2:\nFormulas:\n- Diameter: d = 2r\n- Circumference: C = 2 * pi * r\n- Area: A = pi * r^2\n\nStep 3:\nExample: r = 5\nArea = pi * 25 = 78.54 (approx)\nCircumference = 2 * pi * 5 = 31.42 (approx)\n\nFinal Answer:\nArea = pi * r^2. Circumference = 2 * pi * r."
    },
    {
        "keywords": ["prime", "prime number"],
        "answer": "Step 1:\nA prime number has exactly 2 factors: 1 and itself.\n\nStep 2:\nExamples: 2, 3, 5, 7, 11, 13, 17, 19, 23...\nNote: 1 is NOT prime. 2 is the only even prime.\n\nStep 3:\nTo check if n is prime:\nDivide n by every number from 2 to sqrt(n).\nIf none divide evenly, n is prime.\n\nFinal Answer:\nA prime is divisible only by 1 and itself. Examples: 2, 3, 5, 7, 11..."
    },
    {
        "keywords": ["mean", "average", "arithmetic mean"],
        "answer": "Step 1:\nThe mean (average) is the central value of a dataset.\n\nStep 2:\nFormula: Mean = Sum of all values / Count of values\n\nStep 3:\nExample: [4, 8, 6, 10, 2]\nSum = 30, Count = 5\nMean = 30 / 5 = 6\n\nFinal Answer:\nMean = (Sum of all values) / (Number of values) = 6 in this example."
    },
    {
        "keywords": ["median"],
        "answer": "Step 1:\nThe median is the MIDDLE value of a sorted dataset.\n\nStep 2:\nSort the data first. Then:\n- Odd number of values: middle value is the median\n- Even number of values: average of the two middle values\n\nStep 3:\nExample (5 values): [2, 4, 6, 8, 10] -> Median = 6\nExample (4 values): [2, 4, 6, 8] -> Median = (4+6)/2 = 5\n\nFinal Answer:\nSort the data first. Pick the middle value (or average the two middles)."
    },
    {
        "keywords": ["mode"],
        "answer": "Step 1:\nThe mode is the value that appears MOST frequently in a dataset.\n\nStep 2:\nCount how many times each value appears.\nThe value with the highest count is the mode.\n\nStep 3:\nExample: [3, 5, 3, 7, 3, 5]\n3 appears 3 times, 5 appears 2 times -> Mode = 3\n\nFinal Answer:\nMode = most frequently occurring value. A dataset can have more than one mode."
    },
    {
        "keywords": ["probability"],
        "answer": "Step 1:\nProbability measures how likely an event is to occur.\nRange: 0 (impossible) to 1 (certain).\n\nStep 2:\nFormula: P(Event) = Favorable outcomes / Total possible outcomes\n\nStep 3:\nRules:\n- P(A or B) = P(A) + P(B) - P(A and B)\n- P(A and B) = P(A) x P(B) [if A and B are independent]\n- P(not A) = 1 - P(A)\n\nFinal Answer:\nP(Event) = Favorable / Total. Example: P(rolling 3) = 1/6."
    },
    {
        "keywords": ["matrix", "matrices", "determinant"],
        "answer": "Step 1:\nA matrix is a rectangular array of numbers arranged in rows and columns.\n\nStep 2:\nFor a 2x2 matrix [[a, b], [c, d]]:\n- Determinant: |A| = (a*d) - (b*c)\n- Transpose: swap rows and columns\n\nStep 3:\nInverse (2x2): A^-1 = (1/|A|) * [[d, -b], [-c, a]]\nOnly exists when |A| is not 0.\n\nFinal Answer:\nDet(2x2) = ad - bc. Inverse A^-1 = (1/det) * swapped matrix."
    },
    {
        "keywords": ["logarithm", "what is log", "log base"],
        "answer": "Step 1:\nA logarithm is the INVERSE of exponentiation.\nlog_b(x) = y means b^y = x\n\nStep 2:\nCommon types:\n- log(x) means log base 10 of x\n- ln(x) means log base e of x (natural log)\n\nStep 3:\nKey rules:\n- log(a * b) = log(a) + log(b)\n- log(a / b) = log(a) - log(b)\n- log(a^n) = n * log(a)\n- log(1) = 0\n\nFinal Answer:\nlog_b(x) = y means b^y = x. log(1) = 0, log(b) = 1."
    },
    {
        "keywords": ["percentage", "percent"],
        "answer": "Step 1:\nA percentage is a number out of 100.\n\nStep 2:\nConversions:\n- Fraction to %: multiply by 100. Example: 3/4 = 75%\n- % to decimal: divide by 100. Example: 35% = 0.35\n\nStep 3:\nFinding X% of Y:\n(X / 100) x Y\nExample: 25% of 80 = 0.25 x 80 = 20\n\nFinal Answer:\nX% of Y = (X / 100) * Y. To find what % A is of B: (A/B) * 100."
    },
    {
        "keywords": ["algebra", "what is algebra"],
        "answer": "Step 1:\nAlgebra uses symbols (variables like x, y) to represent unknown values.\n\nStep 2:\nKey terms:\n- Variable: symbol for unknown (e.g. x)\n- Expression: group of terms (e.g. 2x + 3)\n- Equation: two expressions set equal (e.g. 2x + 3 = 11)\n\nStep 3:\nSolving equations: perform the same inverse operation on both sides.\nExample: 2x + 3 = 11 -> 2x = 8 -> x = 4\n\nFinal Answer:\nAlgebra solves for unknowns using variables. Always do the same operation to both sides."
    },
    {
        "keywords": ["trigonometry", "what is sine", "what is cosine", "what is tangent", "soh cah toa"],
        "answer": "Step 1:\nTrigonometry studies relationships between sides and angles in triangles.\n\nStep 2:\nSOH-CAH-TOA (for right-angled triangles):\n- sin(angle) = Opposite / Hypotenuse\n- cos(angle) = Adjacent / Hypotenuse\n- tan(angle) = Opposite / Adjacent\n\nStep 3:\nKey values:\n- sin(30) = 0.5, sin(45) = 0.707, sin(90) = 1\n- cos(0) = 1, cos(90) = 0, tan(45) = 1\n\nFinal Answer:\nSOH-CAH-TOA. Pythagoras identity: sin^2(x) + cos^2(x) = 1."
    },
    {
        "keywords": ["linear equation", "slope", "gradient", "y = mx", "straight line"],
        "answer": "Step 1:\nA linear equation makes a straight line when graphed.\nSlope-intercept form: y = mx + c\n\nStep 2:\nm = slope = (y2 - y1) / (x2 - x1)\nc = y-intercept (where line crosses y-axis)\n\nStep 3:\nTo find equation from two points:\n1. m = (y2 - y1) / (x2 - x1)\n2. Use y = mx + c and substitute one point to find c\n\nFinal Answer:\ny = mx + c. Slope m = rise / run. Parallel lines have equal slopes."
    },
    {
        "keywords": ["factorial", "permutation", "combination"],
        "answer": "Step 1:\nFactorial: n! = n x (n-1) x (n-2) x ... x 1\nExample: 5! = 120\n\nStep 2:\nPermutation (ORDER matters): nPr = n! / (n-r)!\nExample: nP2 = n x (n-1)\n\nStep 3:\nCombination (ORDER does NOT matter): nCr = n! / [r! x (n-r)!]\nExample: 5C3 = 120 / (6 x 2) = 10\n\nFinal Answer:\nnPr = n!/(n-r)! for ordered. nCr = n!/[r!(n-r)!] for unordered selection."
    },
    {
        "keywords": ["sequence", "arithmetic sequence", "geometric sequence"],
        "answer": "Step 1:\nArithmetic sequence: constant difference (d) between terms.\nnth term: an = a1 + (n-1) * d\n\nStep 2:\nGeometric sequence: constant ratio (r) between terms.\nnth term: an = a1 * r^(n-1)\n\nStep 3:\nSum formulas:\n- Arithmetic: Sn = n/2 * (first + last)\n- Geometric: Sn = a1 * (1 - r^n) / (1 - r)\n- Infinite geometric (|r| < 1): S = a1 / (1 - r)\n\nFinal Answer:\nArithmetic: an = a1 + (n-1)d. Geometric: an = a1 * r^(n-1)."
    },
    {
        "keywords": ["vector", "dot product", "cross product", "magnitude"],
        "answer": "Step 1:\nA vector has both magnitude (size) and direction.\nWritten as v = (x, y) in 2D or (x, y, z) in 3D.\n\nStep 2:\nMagnitude: |v| = sqrt(x^2 + y^2 + z^2)\nDot product: a . b = ax*bx + ay*by + az*bz = |a||b|cos(angle)\n\nStep 3:\nCross product (3D): gives a vector perpendicular to both a and b.\n|a x b| = |a||b|sin(angle)\n\nFinal Answer:\nMagnitude |v| = sqrt(x^2+y^2). Dot product gives a scalar; cross product gives a vector."
    },
]


def search_knowledge_base(question: str) -> str:
    """
    Search the built-in knowledge base by keyword matching.
    Returns the best-matching step-by-step answer string, or '' if none found.
    """
    q = question.lower().strip()
    best_score = 0
    best_answer = ""
    for entry in KNOWLEDGE_BASE:
        # Count how many keywords appear in the question
        score = sum(1 for kw in entry["keywords"] if kw in q)
        if score > best_score:
            best_score = score
            best_answer = entry["answer"]
    return best_answer if best_score > 0 else ""


@app.route('/ai-solve', methods=['POST'])
def ai_solve():
    """
    PART 1: AI-powered step-by-step solver.
    Handles both image uploads and text problems.
    """
    global model   # must declare before any use of 'model' in this function
    try:
        # ---- IMAGE MODE ----
        if 'image' in request.files:
            if not ai_available:
                return jsonify({"result": "Error", "steps": "AI is not available."})
            try:
                file = request.files['image']
                text_prompt = request.form.get('problem', 'Solve this step by step')
                img = PIL.Image.open(file)

                image_prompt = (
                    "Solve the math problem in this image. "
                    "Format your answer EXACTLY like this:\n\n"
                    "Step 1:\n[step]\n\nStep 2:\n[step]\n\nFinal Answer:\n[answer]\n\n"
                    "Use NO markdown. Keep steps short."
                )
                response = model.generate_content([image_prompt, text_prompt, img])
                steps_text = response.text
                return jsonify({"result": "Image Solution", "steps": steps_text})
            except Exception as e:
                return jsonify({"result": "Error", "steps": str(e)})

        # ---- TEXT MODE ----
        data = request.get_json(silent=True) or {}
        raw_problem = data.get('problem', '').strip()

        if not raw_problem:
            return jsonify({"result": "Error", "steps": "Please enter a problem."})

        # Normalise input
        problem = raw_problem.replace("^", "**")

        math_result = None
        algo_note   = ""

        # ---- TRY SYMPY FIRST (fast, accurate for math) ----
        try:
            if any(c.isdigit() for c in problem) or '=' in problem:
                transformations = (
                    standard_transformations + (implicit_multiplication_application,)
                )
                problem_lower = problem.lower()

                if '=' in problem:
                    parts = problem_lower.split('=')
                    lhs = parse_expr(parts[0], transformations=transformations)
                    rhs = parse_expr(parts[1], transformations=transformations)
                    solution = sp.solve(sp.Eq(lhs, rhs))
                    math_result = f"x = {solution}"
                    algo_note   = "Equation solved algebraically."

                elif 'diff(' in problem_lower or 'derivative' in problem_lower:
                    clean = re.sub(r'(diff\(|derivative\(|\))', '', problem_lower)
                    expr  = parse_expr(clean.strip(), transformations=transformations)
                    math_result = str(sp.diff(expr))
                    algo_note   = "Derivative calculated."

                elif 'int(' in problem_lower or 'integral' in problem_lower:
                    clean = re.sub(r'(int\(|integral\(|\))', '', problem_lower)
                    expr  = parse_expr(clean.strip(), transformations=transformations)
                    math_result = str(sp.integrate(expr)) + " + C"
                    algo_note   = "Integral calculated."

                else:
                    res = parse_expr(problem_lower, transformations=transformations).evalf()
                    val = float(res)
                    math_result = str(int(val)) if val == int(val) else str(round(val, 6))
                    algo_note   = "Arithmetic evaluated."
        except Exception:
            math_result = None

        # ---- ASK AI FOR STEP-BY-STEP EXPLANATION ----
        ai_steps = ""
        ai_error = ""

        if ai_available:
            try:
                # Build the prompt depending on whether sympy already solved it
                if math_result:
                    prompt = EXPLAIN_PROMPT_TEMPLATE.format(
                        problem=raw_problem, answer=math_result
                    )
                else:
                    prompt = SOLVER_PROMPT_TEMPLATE.format(problem=raw_problem)

                # Try each model in order — fall through if one fails
                for attempt_name in AI_MODEL_NAMES:
                    try:
                        m = genai.GenerativeModel(attempt_name)
                        response = m.generate_content(
                            prompt,
                            generation_config={"max_output_tokens": 800}
                        )
                        ai_steps = response.text
                        model = m   # remember the working model
                        print(f"✅ AI answered using {attempt_name}")
                        break       # success — stop trying other models
                    except Exception as me:
                        err = str(me)
                        print(f"  {attempt_name} failed: {err[:100]}")
                        if '429' in err or 'quota' in err.lower() or 'rate' in err.lower():
                            time.sleep(2)   # brief pause before next model
                        continue

                if not ai_steps:
                    ai_error = (
                        "⚠️ AI is currently busy or rate-limited. "
                        "Please wait a few seconds and try again."
                    )
            except Exception as ex:
                ai_error = f"AI error: {str(ex)}"
                print(f"❌ Solver AI Error: {ai_error}")
        else:
            ai_error = "⚠️ AI is not configured. Please check the API key."

        # ---- FALLBACK: TRY BUILT-IN KNOWLEDGE BASE ----
        # If AI failed AND we have no math result, try the knowledge base
        kb_answer = ""
        if not ai_steps and not math_result:
            kb_answer = search_knowledge_base(raw_problem)

        # ---- BUILD FINAL RESPONSE ----
        if math_result and ai_steps:
            # Best case: sympy answer + AI explanation
            return jsonify({"result": math_result, "steps": ai_steps})

        elif math_result and not ai_steps:
            # Sympy solved it, AI busy — show math result with note
            note = (
                "Step 1:\nThe expression was evaluated mathematically.\n\n"
                f"Final Answer:\n{math_result}"
            )
            return jsonify({"result": math_result, "steps": note})

        elif ai_steps:
            # Pure theory question — AI answered
            return jsonify({"result": "See explanation below ↓", "steps": ai_steps})

        elif kb_answer:
            # AI unavailable, but knowledge base has an answer
            return jsonify({
                "result": "Built-in Answer",
                "steps": kb_answer
            })

        else:
            # Nothing worked
            return jsonify({
                "result": "Topic not found",
                "steps": (
                    "Step 1:\nI could not find an answer for this topic in my built-in knowledge base "
                    "and the AI service is currently unavailable.\n\n"
                    "Step 2:\nFor math expressions (e.g. 2x+5=15, sqrt(16), 3**2+4**2), "
                    "the calculator will solve them directly.\n\n"
                    "Final Answer:\nTry a different topic or check back when the AI service is online."
                )
            })


    except Exception as e:
        return jsonify({"result": "System Error", "steps": str(e)})



# ============================================================
# PART 2: CALCULATOR — Pure Math, No AI
# ============================================================

@app.route('/calculate', methods=['POST'])
def calculate():
    """
    PART 2: Safe calculator using sympy only (no AI, no eval).
    Stores history in database when user_id is available via session.
    """
    data       = request.get_json(silent=True) or {}
    expression = data.get('expression', '').strip()

    if not expression:
        return jsonify({"result": "Error", "error": "Empty expression."})

    result, error = safe_eval_expression(expression)

    if error:
        return jsonify({"result": "Error", "error": error})

    # Save to DB if user is logged in (session-based)
    user_id = session.get('user_id')
    if user_id:
        try:
            entry = CalcHistory(
                user_id=user_id,
                expression=expression,
                result=result
            )
            db.session.add(entry)
            db.session.commit()
        except Exception:
            db.session.rollback()  # Don't fail the calculate request over DB errors

    return jsonify({"result": result})


@app.route('/calc-history', methods=['GET'])
def get_calc_history():
    """Return stored calculation history for logged-in user."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"history": []})

    records = (
        CalcHistory.query
        .filter_by(user_id=user_id)
        .order_by(CalcHistory.created_at.desc())
        .limit(50)
        .all()
    )
    history = [
        {"expression": r.expression, "result": r.result}
        for r in records
    ]
    return jsonify({"history": history})


@app.route('/calc-history', methods=['DELETE'])
def clear_calc_history():
    """Clear all calculator history for logged-in user."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"status": "error", "message": "Not logged in."})
    try:
        CalcHistory.query.filter_by(user_id=user_id).delete()
        db.session.commit()
        return jsonify({"status": "success"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)})


# ============================================================
# AUTH ROUTES (Unchanged — only added session storage)
# ============================================================

@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}

    # Validate required fields
    if not data.get('email') or len(data.get('password', '')) < 6:
        return jsonify({"status": "error", "message": "Invalid data"})

    hashed = generate_password_hash(data['password'], method='pbkdf2:sha256')

    existing = User.query.filter_by(email=data['email']).first()
    if existing:
        return jsonify({"status": "error", "message": "Email already registered."})

    new_user = User(
        username=data.get('username', 'User'),
        email=data['email'],
        password=hashed,
        age=data.get('age'),
        education_type=data.get('eduType'),
        education_details=data.get('eduDetails')
    )
    try:
        db.session.add(new_user)
        db.session.commit()
        return jsonify({"status": "success"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)})


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    user = User.query.filter_by(email=data.get('email')).first()

    if user and check_password_hash(user.password, data.get('password', '')):
        # Store user_id in session for calc history and settings
        session['user_id'] = user.id
        return jsonify({
            "status":   "success",
            "username": user.username,
            "email":    user.email,
            "user_id":  user.id
        })
    return jsonify({"status": "error", "message": "Invalid credentials"})


@app.route('/logout', methods=['POST'])
def logout():
    """Clear user session on logout."""
    session.clear()
    return jsonify({"status": "success"})


# ============================================================
# PART 3: SETTINGS — Profile API
# ============================================================

@app.route('/settings/profile', methods=['GET'])
def get_profile():
    """Return current user profile data."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"status": "error", "message": "Not logged in."})

    user = User.query.get(user_id)
    if not user:
        return jsonify({"status": "error", "message": "User not found."})

    return jsonify({
        "status":    "success",
        "username":  user.username,
        "email":     user.email,
        "age":       user.age or "",
        "education_type":    user.education_type or "",
        "education_details": user.education_details or "",
    })


@app.route('/settings/profile', methods=['PUT'])
def update_profile():
    """Update user's display name."""
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"status": "error", "message": "Not logged in."})

    data = request.get_json(silent=True) or {}
    user = User.query.get(user_id)
    if not user:
        return jsonify({"status": "error", "message": "User not found."})

    new_name = data.get('username', '').strip()
    if not new_name or len(new_name) < 2:
        return jsonify({"status": "error", "message": "Name must be at least 2 characters."})

    user.username = new_name
    try:
        db.session.commit()
        return jsonify({"status": "success", "username": user.username})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)})


# ============================================================
# RUN
# ============================================================
if __name__ == '__main__':
    app.run(debug=True)