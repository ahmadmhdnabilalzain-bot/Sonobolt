"""The DJ checks every whole finished song before it goes into a mix, orders its repair and checks again (DJAI-658, 660).

* ``sheet``   everything that was measured on one finished song, each line with its value, its limit and how it was measured
* ``dj``      his brief, his question and the fixed form of his answer
* ``loop``    check, repair, check again, a few rounds at most and under a cost cap; the song then keeps its own opening
* ``needs``   what he lacked, over all songs, as one ranked list without titles or words

No person takes part. He reads measurements; he hears nothing, and says so.
"""
