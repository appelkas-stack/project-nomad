"""Die algemene bladsy-leser moet algemene veiling-/winkeluitlegte reg lees."""

import unittest

from radar.bronne import webblad

LAYOUTS = """<html><body><header><a href="/cart">Cart</a></header>
<ul class="products">
 <li class="product"><a href="/p/kruger-pond-1898"><img src="/i/1.jpg" alt=""><h2 class="title">1898 ZAR Kruger Pond VF</h2>
   <span class="price">R 14,500.00</span></a><a href="?add-to-cart=12">Add to cart</a></li>
 <li class="product"><a href="/p/qsa"><img src="/i/2.jpg" alt=""><h2 class="title">QSA medal three clasps</h2>
   <span class="price">R 6,900.00</span></a><a href="?add-to-cart=13">Add to cart</a></li>
</ul>
<table class="lots">
 <tr><td>Lot 5</td><td><a href="/lot/5">Boer War POW carved napkin ring, St Helena</a></td><td>R 1 800 - R 2 400</td></tr>
 <tr><td>Lot 6</td><td><a href="/lot/6">Victorian silver teapot, London 1880</a></td><td>R 4 000 - R 6 000</td></tr>
</table>
<ul class="srp-results">
 <li class="s-item"><div class="s-item__image"><a href="/itm/111"><img src="/e/1.jpg" alt="Churchill"></a></div>
   <div class="s-item__info"><a class="s-item__link" href="/itm/111"><div class="s-item__title"><span>Winston Churchill signed typed letter 1949</span></div></a>
   <span class="s-item__price">$4,250.00</span></div></li>
</ul>
<div class="lot"><h3><a href="/lot/9">Paul Kruger presentation pipe</a></h3><a href="/lot/9/bid">Bid now</a> R 9 000</div>
</body></html>"""


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.items = {i["url"].replace("https://w.co.za", ""): i for i in webblad.parse(LAYOUTS, "https://w.co.za/c/x")}

    def test_product_grid_uses_heading_not_price_as_title(self):
        self.assertEqual(self.items["/p/kruger-pond-1898"]["titel"], "1898 ZAR Kruger Pond VF")
        self.assertEqual(self.items["/p/kruger-pond-1898"]["prys"], "R 14,500.00")
        self.assertEqual(self.items["/p/kruger-pond-1898"]["beeld"], "https://w.co.za/i/1.jpg")

    def test_action_links_are_not_items(self):
        self.assertFalse(any("add-to-cart" in u for u in self.items))
        self.assertFalse(any(i["titel"].lower().startswith(("add to cart", "bid now")) for i in self.items.values()))

    def test_table_rows(self):
        self.assertEqual(self.items["/lot/5"]["prys"], "R 1 800")
        self.assertNotIn("teapot", self.items["/lot/5"]["teks"])

    def test_ebay_style(self):
        it = self.items["/itm/111"]
        self.assertEqual(it["titel"], "Winston Churchill signed typed letter 1949")
        self.assertEqual(it["prys"], "$4,250.00")
        self.assertEqual(it["beeld"], "https://w.co.za/e/1.jpg")

    def test_lot_with_bid_button(self):
        self.assertEqual(self.items["/lot/9"]["prys"], "R 9 000")


if __name__ == "__main__":
    unittest.main()
