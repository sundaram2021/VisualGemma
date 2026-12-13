# Flask explainer lesson
"""Authored script: how the Flask codebase turns Python functions into a web app."""


def _scene(chapter, headline, kind, data, speech, takeaway, pose='explain'):
    return dict(chapter=chapter, headline=headline, kind=kind, data=data,
                speech=speech, takeaway=takeaway, pose=pose)


def scenes():
    out = []
    def add(*a, **kw):
        out.append(_scene(*a, **kw))

    add('A website in ten lines', 'A website in ten lines', 'code',
        ['from flask import Flask', 'app = Flask(__name__)', '', '@app.route("/")', 'def hello():', '    return "Hello, World!"'],
        'What if a complete website fit in ten lines of Python? This one really does. Create the application object, connect a web address to a function, and return a page.', 'Ten lines, one working page')
    add('A website in ten lines', 'Run it like a shop', 'equation', ['flask --app app run', 'http://127.0.0.1:5000/'],
        'Save that file as app dot py. Then tell Flask to run it. Open the address in your browser, and there is your page, served by your own machine.', 'One command starts the shop', 'point')
    add('A website in ten lines', 'Built on two shoulders', 'cards', ['Werkzeug', 'Jinja2'],
        'Flask is deliberately small. It stands on two proven shoulders. Werkzeug handles requests and routing. Jinja2 renders templates. Flask itself ties them together.', 'Flask is the glue layer')
    add('A website in ten lines', 'Armin’s Friday project', 'cards', ['2004', 'Pallets'],
        'Austrian developer Armin Ronan built Flask around twenty years ago, partly as an April Fools joke that refused to die. Today the Pallets team maintains it.', 'Born as a joke, kept for work')

    add('Routing: addresses to functions', 'The decorator is a signpost', 'code',
        ['@app.route("/user/<name>")', 'def user(name):', '    return f"Hello {name}!"'],
        'Now watch the decorator do its job. It registers this function for an address pattern. Whatever arrives after user slash becomes the name argument.', 'Decorators register routes', 'point')
    add('Routing: addresses to functions', 'Methods guard the door', 'code',
        ['@app.route("/submit", methods=["POST"])', 'def submit():', '    return "Saved"'],
        'Routes can also restrict which HTTP methods they accept. Here only a POST submission, the kind a form sends, is allowed through this door.', 'Methods pick who may enter')
    add('Routing: addresses to functions', 'Not found? Say so', 'code',
        ['from flask import abort', 'abort(404)'],
        'When no route matches, or your own code cannot find something, abort stops with an honest error status. Four zero four is web language for not found.', 'Honest errors beat blank pages')
    add('Routing: addresses to functions', 'Many doors, one shop', 'chain', ['/', '/user/<name>', '/submit', '/static'],
        'A real application is a bundle of these signposts. Each address leads to exactly one function. That map of addresses is the routing table.', 'Routes form the address map', 'point')

    add('Requests and responses', 'Reading what arrived', 'code',
        ['from flask import request', 'name = request.args.get("name")'],
        'Inside a view, the request object describes what the visitor sent. Query values land in request dot args. Form fields arrive in request dot form.', 'request tells you what arrived')
    add('Requests and responses', 'Sending data back', 'code',
        ['from flask import jsonify', 'return jsonify(ok=True, total=3)'],
        'To answer with structured data instead of a web page, return jsonify. It builds a JSON response with the right content type, ready for JavaScript to consume.', 'jsonify speaks JSON')
    add('Requests and responses', 'Cookies remember you', 'cards', ['Set-Cookie', 'returning visit'],
        'HTTP itself forgets. Flask sets cookies so the next visit can be recognised. That small memory trick powers logins and shopping carts everywhere.', 'Cookies add memory to HTTP')
    add('Requests and responses', 'A round trip', 'chain', ['Browser', 'Werkzeug', 'Your view', 'Response'],
        'Trace one round trip. The browser asks. Werkzeug parses and routes. Your function thinks and answers. The response travels back. That loop is the whole framework.', 'Ask, route, answer, return')

    add('Templates and pages', 'Don’t hand-write HTML', 'code',
        ['from flask import render_template', 'return render_template("user.html", name=name)'],
        'Real pages need more than one line of text. Jinja templates let you write the HTML once, then fill in names and data like blanks in a form.', 'Templates separate page from data')
    add('Templates and pages', 'The template language', 'equation', ['{{ name }}', '{% for item in items %}'],
        'Double braces print a value. Percent signs run small logic such as loops. Confusingly, that percent sign has nothing do with percentages here.', 'Braces print, tags program')
    add('Templates and pages', 'Static files sit still', 'cards', ['CSS', 'Images', 'JavaScript'],
        'Stylesheets, images and browser scripts do not change per visitor. Flask serves those static files directly, so your views only handle the changing parts.', 'Static files just get served')
    add('Templates and pages', 'A page, assembled', 'chain', ['Template', 'Your data', 'Rendered HTML'],
        'Put it together. The template provides structure. Your view provides data. Jinja stitches them into the final HTML the browser displays.', 'Structure plus data equals page', 'point')

    add('Under the hood', 'Everything is WSGI', 'chain', ['Server', 'WSGI app', 'Flask', 'Your view'],
        'Under the hood, a Flask application is a WSGI callable, Python’s standard handshake between web servers and frameworks. Gunicorn speaks it just as happily as Flask’s own server.', 'One standard, many servers')
    add('Under the hood', 'Context travels with you', 'cards', ['request', 'session', 'g'],
        'Flask keeps the current request in a context local. So deep inside your code you can ask for the request without passing it through every function.', 'Context carries the request')
    add('Under the hood', 'Extensions plug in later', 'chain', ['Flask core', 'SQLAlchemy', 'Login', 'Mail'],
        'When the tiny core is not enough, extensions plug in. Databases, logins and mail all attach to the same application object without bloating Flask itself.', 'Grow by plugging in')
    add('Under the hood', 'Debug mode, with care', 'equation', ['flask --app app run --debug', 'Auto-reload + debugger'],
        'Debug mode reloads your code on every save and shows a debugger on errors. It is wonderful while learning, and dangerous on a public server. Never ship it.', 'Debug locally, never publicly')

    add('In production', 'Don’t use the dev server', 'equation', ['gunicorn app:app', 'Workers handle requests'],
        'Flask’s built-in server is for development only. In production, a server like Gunicorn runs several workers in parallel. That division of labour keeps real traffic flowing.', 'Production needs real workers', 'think')
    add('In production', 'Configuration by environment', 'code',
        ['import os', 'SECRET_KEY = os.environ["SECRET_KEY"]'],
        'Real deployments keep secrets out of the code. Read them from environment variables, so the same code base can run safely on many machines.', 'Secrets live in the environment')
    add('In production', 'Your turn: predict the route', 'code',
        ['@app.route("/square/<int:n>")', 'def square(n):', '    return str(n * n)'],
        'Your turn. This route converts the address segment to an integer and squares it. Visit slash square slash nine. What number should the browser show?', 'Predict before it runs', 'think')
    add('In production', 'Eighty one, by n times n', 'equation', ['9 * 9 = 81', 'return str(n * n)'],
        'Eighty one, because nine times nine is eighty one. You have just read a Flask route the way the framework does. Congratulations, you now speak Flask.', 'You can read Flask routes now', 'point')
    return out
