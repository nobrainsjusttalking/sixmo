
# TASK

Technical Specification for Test Form Automation

A solution needs to be implemented for the automatic completion of a test web form (https://sixmo.ru/) and packaged in such a way that an agent can call it on request as a tool/skill.

This task reflects one of the typical scenarios we will be working with in our project (including an agent calling various browser automations, their correct classification, and the proper passing of input data to the required tool). If this task seems too difficult, uninteresting, or fundamentally unrealistic to accomplish, then this vacancy is likely not suitable for you.

The form on the sixmo.ru website has been created solely for the purpose of this test assignment. The completion of this assignment is not paid and has no commercial value.

Maximum deadline for completing the test assignment: 3-4 working days.

What needs to be done:

Implement the automatic completion of the form (https://sixmo.ru/) from start to finish;

Support file upload on the 2nd step;

Take into account that the form consists of several steps and interface elements may behave unstably (change order/position);

Package the result as a tool/skill that can be called via an agent and accept data to fill out the form.

What can be used:

Any programming languages;

Any libraries and frameworks;

Any IDEs;

Any AI models;

Any AI agents for programming;

Any external materials, including GitHub and other open sources.

The executor has no limitations in choosing tools and approaches.

When the task is considered completed:

The form is completed automatically from start to finish;

A file is uploaded at the required step;

A final result is obtained at the end;

The solution can be called via a tool/skill.

How to submit the result:
The final result must be placed in a GitHub repository and a link to it provided.

# PAGE ONE SAYS 

Test task
Adaptive multi-step form

You have to go through a short multi-step form.
Important: there are no correct answers to questions in this form - the filling process itself is important. The subject of questions does not carry a semantic load and is used only as a background for a task.
What awaits you
2 stages of formRandom order of the fieldsFloating DOM-structureStep Loading DelaysLoading the file
Important

The form is small, but specially made so that a flexible approach to automation is required.
Features

Some fields can change order, and the stages may not open immediately, so the script should be flexible and stable.

# DOM EXAMPLE

<html lang="en"><head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Adaptive Flow Challenge</title>
    <script type="module" crossorigin="" src="/assets/index-DFwicIQx.js"></script>
    <link rel="stylesheet" crossorigin="" href="/assets/index-C1f_v03C.css">
  </head>
  <body>
    <div id="root"><main class="app-shell theme-9fmb"><form class="step-card"><div class="step-header"><p class="eyebrow">Stage 1</p><h2>The first stage</h2><p>Answer a few short questions and move on.</p></div><div class="field-grid"><div id="us81zk8nl9" class="field-shell 2159abb761 2wvmjwdl 5clznha9 layout-stack" data-field-key="favorite_color"><div class="label-rail" id="0r10f5cjxw" data-label-node="ot70cvqbxx"><span class="field-index">Block 1</span><div class="label-pocket y91n6s3w"><label class="field-label" for="q9r7lihfjx">What faculty was Harry Potter assigned to?</label><p class="field-helper">Write the name of the faculty.</p></div></div><div class="input-rail imgqk1lt" data-input-node="jtp133kv16"><input id="q9r7lihfjx" class="0r70o6f" type="text" autocomplete="off" placeholder="Griffindor" value=""></div></div><div id="hm4bsv3mtx" class="field-shell ec2b22ef46 6vg4tt5y xkoulyrg layout-split" data-field-key="orbital_path"><div class="label-rail" id="oqad5qvxyg" data-label-node="shmbay7n3q"><span class="field-index">Block 2</span><div class="label-pocket ywodk506"><label class="field-label" for="mj9ellv8np">What is the name of the school where Harry, Ron and Hermione studied?</label><p class="field-helper">Choose the correct option.</p></div></div><div class="input-rail jrjdtzmm" data-input-node="rtwnxporr4"><select id="mj9ellv8np" class="dtu328w"><option value="">Выберите вариант</option><option value="arc-lumen">Хогвартс</option><option value="halo-9">Дурмстранг</option><option value="drift-west">Шармбатон</option></select></div></div><div id="8gp3dg2v6z" class="field-shell 984a1ea585 nbps1wx9 sj5hdw1k layout-split" data-field-key="logic_mode"><div class="label-rail" id="zl8rwn4i62" data-label-node="92ajipek3t"><span class="field-index">Block 3</span><div class="label-pocket 5xgr9xyp"><label class="field-label" for="rdzpbllfpb">What was Harry Potter's name?</label><p class="field-helper">Write a short answer.</p></div></div><div class="input-rail qx7ch24w" data-input-node="u7qxlstcnk"><input id="rdzpbllfpb" class="v9lpvdi" type="text" autocomplete="off" placeholder="Bukley" value=""></div></div></div><button type="submit" class="primary-button">Continuing</button></form></main></div>
  
  
</body></html>
