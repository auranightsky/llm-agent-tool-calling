# Tool-Calling AI assistant

### This project has three main parts
- Build: Create a small AI assistant that can use Python tools.
- Improve: Give the assistant clearer instructions about when and how to use those tools.
- Evaluate: Test whether the improved instructions actually make the assistant more reliable.
- The LLM is the decision-maker. It interprets the request and decides whether a tool is needed.
- Python executes the tools. The LLM requests a function call; your program validates and executes it.
- The evaluation system measures behavior. It checks whether the agent did what it was supposed to do.


### Project goal 
We'll build a small AI assistant that can answer questions about university courses.
Imagine a university has the following course catalogue:

| Course | Credits | Prerequisite |
|---|---:|---|
| Python Programming | 3 | None |
| Machine Learning | 3 | Python Programming |
| Deep Learning | 3 | Machine Learning |
| Statistics | 2 | None |

The assistant will be able to answer questions such as:
- How many credits is Machine Learning?
- What is the prerequisite for Deep Learning?
- How many credits are Python Programming and Statistics combined?
- Do you have information about Computer Vision?
We deliberately choose a small course catalogue because our goal isn't to build the world's best university assistant. Our goal is to study how reliably an LLM uses tools.

### LLM Agent Tool-Calling Workflow

```text
            STUDENT QUESTION
                  |
                  v
             LLM AGENT
                  |
                  v
       Identify Student Information
                  |
                  v
       PNU + Department + Degree
                  |
                  v
          SEARCH ONLINE SOURCES
                  |
        +---------+---------+
        |         |         |
        v         v         v
     Graduate   Course   Department
     Regulations Catalogue Notices
        |         |         |
        +---------+---------+
                  |
                  v
          EXTRACT INFORMATION
                  |
                  v
          VERIFY INFORMATION
                  |
                  v
          SEND DATA TO LLM
                  |
                  v
        COMPREHENSIVE SUMMARY
```

**Local Search**: Searches a fixed CSV dataset downloaded from the PNU course catalogue.<br>
**Live Search**: Searches the current PNU website for course information.
