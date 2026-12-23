"""Master and workers of a distributed run on the asyncio engine.

The master owns the clock, the load shape and the results; workers run the users it assigns to
them and send every record back. ``wire`` holds the frames and the authentication, ``assignment``
decides who runs which users, ``outbox`` keeps records until the master confirmed them.
"""
