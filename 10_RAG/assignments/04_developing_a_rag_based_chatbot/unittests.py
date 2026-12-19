# Grader helpers for Assignment 4. Each test_* function takes a learner function, builds a list of
# test_case results inside a nested g(), calls print_feedback(cases), and assumes the LLM/API
# environment is available when run. test_case fields (failed, msg, want, got) describe failures.
import os
import re
import time
import together
from dlai_grader.grading import test_case, print_feedback
from types import FunctionType
import numpy as np
import joblib


# Verifies the FAQ/product router: the learner function must be a Python function, run without
# raising on an FAQ query, return a str, and contain only one word so it is a clean route label.
def test_check_if_faq_or_product(learner_func):
    def g():
        # Every test follows this shape: check the object is a function, call it in a try/except,
        # and append test_case results whose failed/msg/want/got fields print_feedback renders.
        function_name = learner_func.__name__
        cases = []
        t = test_case()
        if not isinstance(learner_func, FunctionType):
            t.failed = True
            t.msg = f"{learner_func} has incorrect type"
            t.want = FunctionType
            t.got = type(learner_func)
            return [t]
        cases.append(t)
        query = "What are your working hours?"
        try:
            output = learner_func(query)
        except Exception as e:
            t.failed = True
            t.msg = f"{function_name} raised an exception with the following parameters query = {query}"
            t.want = f"{function_name} must run without exceptions"
            t.got = str(e)
            return [t]
        cases.append(t)
            
        t = test_case()
        if not isinstance(output, str):
            t.failed = True
            t.msg = f"{function_name} have wrong type"
            t.want = str
            t.got = type(output)
            return [t]
        cases.append(t)
        t = test_case()
        if len(output.split()) != 1:
            t.failed = True
            t.msg = f"Output must have only one word"
            t.want = "One element"
            t.got = output      
        cases.append(t)
        return cases

    cases = g()
    print_feedback(cases)

# Checks query_on_faq runs on an FAQ query and returns a dict (its kwargs request payload), which
# is the handoff format the script expects to unpack into the LLM helper.
def test_query_on_faq(learner_func):
    def g():
        function_name = learner_func.__name__
        cases = []
        t = test_case()
        if not isinstance(learner_func, FunctionType):
            t.failed = True
            t.msg = f"{learner_func} has incorrect type"
            t.want = FunctionType
            t.got = type(learner_func)
            return [t]
        query = "What are your working hours?"
        try:
            output = learner_func(query)
        except Exception as e:
            t.failed = True
            t.msg = f"{function_name} raised an exception with the following parameters query = {query}"
            t.want = f"{function_name} must run without exceptions"
            t.got = str(e)
            return [t]
            
        t = test_case()
        if not isinstance(output, dict):
            t.failed = True
            t.msg = f"{function_name} have wrong type"
            t.want = str
            t.got = type(output)
            return [t]
        cases.append(t)
        return cases

    cases = g()
    print_feedback(cases)


# Checks decide_task_nature runs without raising on an FAQ-style sample and returns a str label.
def test_decide_task_nature(learner_func):
    def g():
        function_name = learner_func.__name__
        cases = []
        t = test_case()
        if not isinstance(learner_func, FunctionType):
            t.failed = True
            t.msg = f"{learner_func} has incorrect type"
            t.want = FunctionType
            t.got = type(learner_func)
            return [t]
        query = "What are your working hours?"
        try:
            output = learner_func(query)
        except Exception as e:
            t.failed = True
            t.msg = f"{function_name} raised an exception with the following parameters query = {query}"
            t.want = f"{function_name} must run without exceptions"
            t.got = str(e)
            return [t]
            
        t = test_case()
        if not isinstance(output, str):
            t.failed = True
            t.msg = f"{function_name} have wrong type"
            t.want = str
            t.got = type(output)
            return [t]
        cases.append(t)
        return cases

    cases = g()
    print_feedback(cases)


# Checks get_params_for_task returns a dict containing 'top_p' and 'temperature', then verifies
# sampling sanity for 'technical', 'creative', and an unknown task label (top_p < 1, temperature <= 1.3).
def test_get_params_for_task(learner_func):
    def g():
        function_name = learner_func.__name__
        cases = []
        t = test_case()
        if not isinstance(learner_func, FunctionType):
            t.failed = True
            t.msg = f"{learner_func} has incorrect type"
            t.want = FunctionType
            t.got = type(learner_func)
            return [t]
        cases.append(t)
        task = 'technical'
        t = test_case()

        try:
            output = learner_func(task)
        except Exception as e:
            t.failed = True
            t.msg = f"{function_name} raised an exception with the following parameters task = {task}"
            t.want = f"{function_name} must run without exceptions"
            t.got = str(e)
            return [t]
        cases.append(t)
            
        t = test_case()
        if not isinstance(output, dict):
            t.failed = True
            t.msg = f"{function_name} have wrong type"
            t.want = dict
            t.got = type(output)
            return [t]
        cases.append(t)
        
        t = test_case()
        if 'top_p' not in output:
            t.failed = True
            t.msg = f"top_p missing nas a dictionary key"
            t.want = 'top_k must be in dictionary keys'
            t.got = output.keys()
            return [t]
        cases.append(t)
        
        t = test_case()
        if 'temperature' not in output:
            t.failed = True
            t.msg = f"temperature missing nas a dictionary key"
            t.want = 'temperature must be in dictionary keys'
            t.got = output.keys()
            return [t]
        cases.append(t)
        
        # Exercise both named presets and an unrecognized label to confirm the default fallback.
        tasks = ['technical', 'creative', 'asd']
        for task in tasks:
            output = learner_func(task)
            t = test_case()
            if output['top_p'] >= 1:
                t.failed = True
                t.msg = "top_p cannot be greater than 1"
                t.want = "top_p < 1"
                t.got = f"top_p = {output['top_p']} for label = {task}"
            if output['temperature'] > 1.3:
                t.failed = True
                t.msg = f"temperature is too high for label = {task}"
                t.want = "temperature must be less than 1.3 and if closer to 1.3 top_p must be low"
                t.got = f"temperature = {output['temperature']} for label = {task}"
            cases.append(t)
    
        return cases
    cases = g()
    print_feedback(cases)

# Local copy of the lesson's JSON cleanup + parser for grader use: strips newlines, single quotes,
# and doubled braces, then json.loads; decode errors return None instead of raising.
import json
def parse_json_output(llm_output: str) -> dict:
    """
    Parses a string output from an LLM into a JSON object.

    This function attempts to clean and parse a JSON-formatted string produced by an LLM.
    The input string might contain minor formatting issues, such as unnecessary newlines or single quotes
    instead of double quotes. The function attempts to correct such issues before parsing.

    Parameters:
    - llm_output (str): The string output from the LLM that is expected to be in JSON format.

    Returns:
    - dict or None: A dictionary if parsing is successful, or None if the input string cannot be parsed into valid JSON.

    Exception Handling:
    - In case of a JSONDecodeError during parsing, an error message is printed, and the function returns None.
    """
    try:
        # Since the input might be improperly formatted, ensure any single quotes are removed
        llm_output = llm_output.replace("\n", '').replace("'",'').replace("}}", "}").replace("{{", "{")  # Remove any erroneous structures
        
        # Attempt to parse JSON directly provided it is a properly-structured JSON string
        parsed_json = json.loads(llm_output)
        return parsed_json
    except json.JSONDecodeError as e:
        print(f"JSON parsing failed: {e}")
        return None
    
# Checks generate_metadata_from_query runs on sample queries and that at least one output can be
# parsed by the local parse_json_output helper; it tries queries until one yields a dict.
def test_generate_metadata_from_query(learner_func):
    def g():

        function_name = learner_func.__name__
        cases = []
        t = test_case()
        if not isinstance(learner_func, FunctionType):
            t.failed = True
            t.msg = f"{learner_func} has incorrect type"
            t.want = FunctionType
            t.got = type(learner_func)
            return [t]
        cases.append(t)
        
        # Smoke call: the function must not raise on a sample query before the JSON retry loop.
        query = "What are the blue t-shirts you have available?"
        try:
            output = learner_func(query)
        except Exception as e:
            t.failed = True
            t.msg = f"{function_name} raised an exception with the following parameters query = {query}"
            t.want = f"{function_name} must run without exceptions"
            t.got = str(e)
            return [t]
        # Try several phrasings; one valid JSON output is enough for the test to pass.
        queries = ["What are the blue t-shirts you have available?", "Give-me three example of shoes.", "Make a wonderful look for a night party."]
        for i,query in enumerate(queries):
            t = test_case()
            try:
                output = learner_func(query)
            except Exception as e:
                t.failed = True
                t.msg = f"{function_name} raised an exception with the following parameters query = {query}"
                t.want = f"{function_name} must run without exceptions"
                t.got = str(e)
                return [t]
            try:
                json_output = parse_json_output(output)
            except Exception as e:
                t.failed = True
                t.msg = f"{function_name} raised an exception when trying to decode to JSON. Output of {learner_func} = {output}"
                t.want = f"Output must be parseable by parse_json_output"
                t.got = str(e)
                return [t]
            # Stop on the first output that parses into a dict.
            if json_output is not None:
                break
            # Only when the final query also fails to produce valid JSON is this case marked failed.
            if i == len(queries) - 1:
                t.failed = True
                t.msg = f"Your solution could not provide a valid json for any of the test queries. Test queries = {queries}"
                t.want = "At least one output for the test queries should provide a valid JSON"
                t.got = "Every output returned a None object from parse_json_output"
                return [t]
            
        cases.append(t)
        
        return cases

    cases = g()
    print_feedback(cases)
