# -*- encoding: utf-8 -*-
"""Selenium-driven basic functional tests of Go Botany.

Two environmental variables control the behavior of these tests.

* SELENIUM - If this variable is not provided, then Selenium simply
  starts up a local browser.  But if it is provided, then it should be
  the URL of a selenium remote server - either one you have set up on
  one of your own machines by running the "standalone" server you can
  download from their web site, or one run by Sauce Labs, who will
  provide the URL for you on their web site.

* SIMPLEHOST - The hostname on which you have the Simple Key running.
  Defaults to `localhost` if not set.

"""
import os
import re
import requests
import time
import unittest
from contextlib import contextmanager
from datetime import datetime
from django.test.testcases import TestCase
from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException, StaleElementReferenceException
    )
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from gobotany.settings import SHARE_SECTION_FULL_NAME, SHARE_SECTION_SLUG

class FunctionalTestCase(TestCase):

    @classmethod
    def setUpClass(cls):
        if 'SELENIUM' in os.environ:
            cls.driver = webdriver.Remote(os.environ['SELENIUM'], {
                    "browserName": "internet explorer",
                    #"version": "9",
                    "platform": "WINDOWS",
                    "javascriptEnabled": True,
                    "max-duration": 300,
                    })
        else:
            #cls.driver = webdriver.Firefox()
            cls.driver = webdriver.Chrome()

        if 'SIMPLEHOST' in os.environ:
            cls.host = 'http://' + os.environ['SIMPLEHOST']
            cls.base = ''
        else:
            cls.host = 'http://localhost:8000'
            cls.base = ''

    @classmethod
    def tearDownClass(cls):
        cls.driver.close()
        cls.driver.quit()
        del cls.driver

    def setUp(self):
        self.driver.implicitly_wait(0)  # reset to zero wait time

    # Helpers
    def css1(self, *args, **kw):
        element = self.driver.find_element(By.CSS_SELECTOR, *args, **kw)
        return element

    def css(self, *args, **kw):
        elements = self.driver.find_elements(By.CSS_SELECTOR, *args, **kw)
        return [ e for e in elements if self.is_displayed(e) ]

    def url(self, path):
        """Compute and return a site URL."""
        return self.base + path

    def aurl(self, path):
        """Compute and return a full URL that includes the hostname."""
        return self.host + self.url(path)

    def get(self, path):
        """Retrieve a URL, and return the driver object."""
        self.driver.get(self.aurl(path))
        return self.driver

    @contextmanager
    def wait(self, seconds):
        self.driver.implicitly_wait(seconds)
        try:
            yield
        finally:
           self.driver.implicitly_wait(0)

    def wait_on(self, timeout, function, *args, **kw):
        t0 = t1 = time.time()
        while t1 - t0 < timeout:
            try:
                v = function(*args, **kw)
                if v:
                    return v
            except NoSuchElementException:
                pass
            time.sleep(0.1)
            t1 = time.time()
        return function(*args, **kw)  # one last try to really raise exception

    def wait_until_disappear(self, timeout, selector):
        t0 = t1 = time.time()
        while t1 - t0 < timeout:
            elements = self.css(selector)
            if len(elements) == 0:
                return
            time.sleep(0.1)
            t1 = time.time()
        raise RuntimeError(
            'after %s seconds there are still %s elements that match %r'
            % (timeout, len(elements), selector))

    def is_displayed(self, element):
        """Return whether an element is visible on the page."""
        try:
            return element.is_displayed()
        except StaleElementReferenceException:
            return False

    def hide_django_debug_toolbar(self):
        # Dismiss the Django Debug toolbar if it is visible.
        try:
            toolbar = self.css1('#djDebugToolbar')
        except NoSuchElementException:
            pass
        else:
            if self.is_displayed(toolbar):
                self.css1('#djHideToolBarButton').click()


class BasicFunctionalTests(FunctionalTestCase):

    # Tests

    def test_home_page_shows_one_banner_image(self):
        self.get('/')
        images = self.css('#banner > img')
        self.assertEqual(len(images), 1)


class NavigationFunctionalTests(FunctionalTestCase):

    # Header navigation items: current section highlight

    def _is_nav_item_highlighted(self, page_path, css_selector):
        self.get(page_path)
        item = self.css(css_selector)
        return (item is not None)

    def test_header_home_item_highlighted(self):
        self.assertTrue(self._is_nav_item_highlighted('/',
            'header li.home::after'))

    def test_header_simple_key_item_highlighted(self):
        self.assertTrue(self._is_nav_item_highlighted(
            '/simple/', 'header li.simple::after'))

    def test_header_simple_key_item_highlighted_within_section(self):
        self.assertTrue(self._is_nav_item_highlighted(
            '/simple/woody-plants/', 'header li.simple::after'))

    def test_header_plantshare_item_highlighted(self):
        self.assertTrue(
            self._is_nav_item_highlighted(f'/{SHARE_SECTION_SLUG}/',
                'header li.plantshare::after'))

    def test_header_plantshare_item_highlighted_within_section(self):
        self.assertTrue(
            self._is_nav_item_highlighted(
                f'/{SHARE_SECTION_SLUG}/accounts/register/',
                'header li.plantshare::after'))

    def test_header_full_key_item_highlighted(self):
        self.assertTrue(self._is_nav_item_highlighted(
            '/full/', 'header li.full::after'))

    def test_header_full_key_item_highlighted_within_section(self):
        self.assertTrue(self._is_nav_item_highlighted(
            '/full/woody-plants/', 'header li.full::after'))

    def test_header_dkey_item_highlighted(self):
        self.assertTrue(
            self._is_nav_item_highlighted('/dkey/', 'header li.dkey::after'))

    def test_header_dkey_item_highlighted_within_section(self):
        self.assertTrue(
            self._is_nav_item_highlighted('/dkey/Key-to-the-Families/',
                'header li.dkey::after'))

    def test_header_teaching_item_highlighted(self):
        self.assertTrue(
            self._is_nav_item_highlighted('/teaching/',
                'header li.teaching::after'))

    def test_header_about_item_highlighted(self):
        self.assertTrue(
            self._is_nav_item_highlighted('/about/', 'header li.help::after'))

    def test_header_about_item_highlighted_within_section(self):
        self.assertTrue(
            self._is_nav_item_highlighted('/start/', 'header li.help::after'))


class FilterFunctionalTests(FunctionalTestCase):

    def wait_on_species(self, expected_count, seconds=5):
        """Wait for a new batch of species to be displayed."""
        self.wait_on(seconds, self.css1, 'div.plant.in-results')

        # Returning several hundred divs takes ~10 seconds, so we have
        # jQuery count the divs for us and just return the count.

        plant_div_count = self.driver.execute_script(
            "return $('div.plant.in-results').length;")
        self.assertEqual(plant_div_count, expected_count)

        # Split "9 species matched" into ["9", "species", "matched"].

        count_words = self.css1('.species-count-heading').text.split()
        count = int(count_words[0])
        self.assertEqual(count, expected_count)

    def test_multiple_choice_filters(self):

        # Does the page load and show 18 species?

        prevent_intro_overlay = '#_view=photos'
        self.get('/ferns/lycophytes/' + prevent_intro_overlay)
        self.wait_on_species(18)

        # filter on Rhode Island

        self.css1('#state_distribution').click()
        time.sleep(2.0)
        count = self.css1(
            'input[value="Rhode Island"] + .choice-label .count').text
        self.assertEqual(count, '(13)')
        self.css1('input[value="Rhode Island"]').click()
        self.css1('.apply-btn').click()
        self.wait_on_species(13)

        # filter on wetlands

        self.css1('#habitat_general').click()
        time.sleep(2.0)
        count = self.css1(
            'input[value="wetlands"] + .choice-label .count').text
        self.assertEqual(count, '(3)')
        self.css1('input[value="wetlands"]').click()
        self.css1('.apply-btn').click()
        self.wait_on_species(3)

        # switch from wetlands to terrestrial

        self.css1('#habitat_general').click()
        time.sleep(2.0)
        count = self.css1(
            'input[value="terrestrial"] + .choice-label .count').text
        self.assertEqual(count, '(10)')
        self.css1('input[value="terrestrial"]').click()
        self.css1('.apply-btn').click()
        self.wait_on_species(10)

        # clear the New England state

        self.css1('#state_distribution .clear-filter').click()
        self.wait_on_species(14)

    def list_family_choices(self):
        menu_options = self.css('select#families option')
        texts = [option.text for option in menu_options
                 if len(option.text) > 0]
        return texts

    def list_genus_choices(self):
        menu_options = self.css('select#genera option')
        texts = [option.text for option in menu_options
                 if len(option.text) > 0]
        return texts

    def test_family_genus_filters(self):

        all_families = [
            'Huperziaceae', 'Isoetaceae', 'Lycopodiaceae',
            'Selaginellaceae',
            ]
        all_genera = [
            'Dendrolycopodium', 'Diphasiastrum', 'Huperzia',
            'Isoetes', 'Lycopodiella', 'Lycopodium', 'Selaginella',
            'Spinulum',
            ]

        # Does the page load and show 18 species?

        prevent_intro_overlay = '#_view=photos'
        self.get('/simple/ferns/lycophytes/' + prevent_intro_overlay)
        self.wait_on_species(18)

        # Do the family and genus dropdowns start by displaying all options?

        self.assertEqual(self.list_genus_choices(), all_genera)
        self.assertEqual(self.list_family_choices(), all_families)

        # Try selecting a family.

        self.css1('select#families option[value="Lycopodiaceae"]').click()
        self.css1('button#family_apply').click()
        self.wait_on_species(11)
        self.assertEqual(self.list_family_choices(), all_families)
        self.assertEqual(self.list_genus_choices(), [
                'Dendrolycopodium', 'Diphasiastrum',
                'Lycopodiella', 'Lycopodium', 'Spinulum',
                ])

        # Clear the family.

        self.css1('select#families option[value=""]').click()
        self.css1('button#family_apply').click()
        self.assertEqual(self.list_family_choices(), all_families)
        self.assertEqual(self.list_genus_choices(), all_genera)

        # Try selecting a genus first.

        self.css1('select#genera option[value="Lycopodium"]').click()
        self.css1('button#genus_apply').click()
        self.wait_on_species(2)
        self.assertEqual(self.list_family_choices(), ['Lycopodiaceae'])
        self.assertEqual(self.list_genus_choices(), all_genera)

        # Select the one family that is now possible.

        self.css1('select#families option[value="Lycopodiaceae"]').click()
        self.css1('button#family_apply').click()
        self.wait_on_species(2)
        self.assertEqual(self.list_family_choices(), ['Lycopodiaceae'])
        self.assertEqual(self.list_genus_choices(), [
                'Dendrolycopodium', 'Diphasiastrum',
                'Lycopodiella', 'Lycopodium', 'Spinulum',
                ])

        # Clear the genus, leaving the family in place.

        self.css1('select#genera option[value=""]').click()
        self.css1('button#genus_apply').click()
        self.wait_on_species(11)
        self.assertEqual(self.list_family_choices(), all_families)
        self.assertEqual(self.list_genus_choices(), [
                'Dendrolycopodium', 'Diphasiastrum',
                'Lycopodiella', 'Lycopodium', 'Spinulum',
                ])

    def test_thumbnail_presentation(self):

        # Are different images shown upon selecting "Show photos of" choices?

        prevent_intro_overlay = '#_view=photos'
        self.get('/simple/ferns/lycophytes/' + prevent_intro_overlay)
        self.wait_on_species(18)
        e = self.css1('.plant-list div button div.plant-img-container img')
        assert '-ha-' in e.get_attribute('src')
        self.css1(
            '#results-display #image-types option[value="shoots"]').click()
        assert '-sh-' in e.get_attribute('src')

    def test_show_photos_menu_default_item(self):

        # Verify that "plant form" is the default menu item for lycophytes.

        self.get('/simple/ferns/lycophytes/')
        self.wait_on_species(18)
        self.css1('#intro-overlay .continue').click()
        e = self.css1('.plant-list div button div.plant-img-container img')
        assert '-ha-' in e.get_attribute('src')   # 'ha' = 'plant form' image
        menu_items = self.css('#results-display #image-types option')
        self.assertTrue(len(menu_items) > 0)
        for menu_item in menu_items:
            if menu_item.text == 'plant form':
                self.assertEqual('true', menu_item.get_attribute('selected'))
            else:
                self.assertEqual(None, menu_item.get_attribute('selected'))

    def test_show_photos_menu_omitted_items(self):

        # Verify that certain menu items are omitted from the "Show
        # Photos of" menu for lycophytes.

        OMITTED_ITEMS = ['flowers and fruits', 'inflorescences', 'leaves',
                         'stems']
        self.get('/simple/ferns/lycophytes/')
        self.wait_on_species(18)
        self.css1('#intro-overlay .continue').click()
        for i in range(4):
            try:
                self.css1('#results-display #image-types').click()
            except Exception:
                if i == 3:
                    raise
            else:
                break
        menu_items = self.css('#results-display #image-types option')
        self.assertTrue(len(menu_items) > 0)
        for menu_item in menu_items:
            self.assertTrue(menu_item.text not in OMITTED_ITEMS)

    def test_missing_image_has_placeholder_text(self):
        self.get('/simple/aquatic-plants/non-thalloid-aquatic/')
        self.wait_on_species(52)
        self.css1('#intro-overlay .continue').click()
        self.css1(
            '#results-display #image-types option[value="flowers"]').click()
        # Verify that an image is present for the first visible plant.
        e = self.css1(
            '.plant-list .plant img[alt="Alisma subcordatum: flowers 1"]')
        assert '-fl-' in e.get_attribute('src')
        # Verify that there are, in fact, some plants in this subgroup
        # which do not yet have images for this image type.
        missing_images = self.css('.plant-list .plant .missing-image p')
        assert len(missing_images) > 0
        self.assertEqual('Image not available yet', missing_images[0].text)

    def test_get_more_filters(self):
        FILTERS_CSS = 'ul.option-list li'

        prevent_intro_overlay = '#_view=photos'
        self.get('/ferns/lycophytes/' + prevent_intro_overlay)
        self.wait_on_species(18)

        filters = self.css(FILTERS_CSS)
        n = len(filters)
        self.css1('#question-nav .get-more button').click()

        self.wait_on(5, self.css, '#sb-container button.get-choices-ready')
        self.css1('#sb-container button.get-choices-ready').click()

        # Hacky, pile-specific way to wait on the choices to appear:
        self.wait_on(1, self.css, 'li#spore_surface_ly')
        filters = self.css(FILTERS_CSS)
        self.assertEqual(len(filters), n + 3)

    def test_length_filter(self):
        RANGE_DIV_CSS = '.permitted_ranges'
        INPUT_METRIC_CSS = 'input[name="measure_metric"]'
        INSTRUCTIONS_CSS = '.working-area .instructions'
        FILTER_LINK_CSS = '#plant_height_rn'

        self.get(
            '/simple/non-monocots/remaining-non-monocots/#_filters=family,genus,plant_height_rn'
            )
        self.wait_on_species(501, seconds=11)   # Big subgroup, wait longer

        self.css1(FILTER_LINK_CSS).click()
        self.wait_on(5, self.css, RANGE_DIV_CSS)

        sidebar_value_span = self.css1('#plant_height_rn .value')
        range_div = self.css1(RANGE_DIV_CSS)
        measure_input = self.css1(INPUT_METRIC_CSS)
        instructions = self.css1(INSTRUCTIONS_CSS)
        apply_button = self.css1('.apply-btn')

        self.assertIn(' 10 mm – 15000 mm', range_div.text)
        self.assertEqual(
            'Change the value to get a new set of matching species.',
            instructions.text)

        # Type in a big number and watch the number of advertised
        # matching species change with each digit.

        measure_input.send_keys('1')
        self.assertIn('to get 37 matching species', instructions.text)

        measure_input.send_keys('0')  # '10'
        self.assertIn('to get 40 matching species', instructions.text)

        measure_input.send_keys('0')  # '100'
        self.assertIn('to get 229 matching species', instructions.text)

        measure_input.send_keys('0')  # '1000'
        self.assertIn('to get 190 matching species', instructions.text)

        measure_input.send_keys('0')  # '10000'
        self.assertIn('to get 1 matching species', instructions.text)

        measure_input.send_keys('0')  # '100000'
        self.assertEqual('', instructions.text)

        # Submitting when there are no matching species does nothing.

        unknowns = 17

        apply_button.click()  # should do nothing
        self.assertEqual(sidebar_value_span.text, '')

        measure_input = self.css1(INPUT_METRIC_CSS)
        measure_input.send_keys(Keys.BACK_SPACE)  # '10000'
        instructions = self.css1(INSTRUCTIONS_CSS)
        self.assertIn('to get 1 matching species', instructions.text)
        apply_button.click()
        self.wait_on_species(unknowns + 1)
        self.assertEqual(sidebar_value_span.text, '10000 mm')

        self.css1(FILTER_LINK_CSS).click()
        time.sleep(0.5)   # Wait a bit before proceeding
        measure_input = self.css1(INPUT_METRIC_CSS)
        measure_input.send_keys(Keys.BACK_SPACE)  # '1000'
        instructions = self.css1(INSTRUCTIONS_CSS)
        self.assertIn('to get 190 matching species', instructions.text)
        apply_button.click()
        self.wait_on_species(unknowns + 190)
        self.assertEqual(sidebar_value_span.text, '1000 mm')

        # Switch to cm and then m.

        self.css1(FILTER_LINK_CSS).click()
        time.sleep(0.5)   # Wait a bit before proceeding
        measure_input = self.css1(INPUT_METRIC_CSS)
        self.css1('input[value="cm"]').click()
        range_div = self.css1(RANGE_DIV_CSS)
        self.assertIn(' 1 cm – 1500 cm', range_div.text)
        instructions = self.css1(INSTRUCTIONS_CSS)
        self.assertIn('to get 1 matching species', instructions.text)
        apply_button.click()
        self.wait_on_species(unknowns + 1)
        self.assertEqual(sidebar_value_span.text, '1000 cm')

        self.css1(FILTER_LINK_CSS).click()
        time.sleep(0.5)   # Wait a bit before proceeding
        measure_input = self.css1(INPUT_METRIC_CSS)
        self.css1('input[value="m"]').click()
        range_div = self.css1(RANGE_DIV_CSS)
        self.assertIn(' 0.01 m – 15 m', range_div.text)
        instructions = self.css1(INSTRUCTIONS_CSS)
        self.assertEqual('', instructions.text)
        apply_button.click()  # should do nothing
        self.assertEqual(sidebar_value_span.text, '1000 cm')

        # Three backspaces are necessary to reduce '1000' meters down to
        # the acceptable value of '1' meter.

        measure_input = self.css1(INPUT_METRIC_CSS)
        time.sleep(0.5)   # Wait a bit before proceeding
        measure_input.send_keys(Keys.BACK_SPACE)  # '100'
        instructions = self.css1(INSTRUCTIONS_CSS)
        self.assertIn('', instructions.text)

        measure_input.send_keys(Keys.BACK_SPACE)  # '10'
        instructions = self.css1(INSTRUCTIONS_CSS)
        self.assertIn('to get a new set of matching species',
            instructions.text)

        measure_input.send_keys(Keys.BACK_SPACE)  # '1'
        instructions = self.css1(INSTRUCTIONS_CSS)
        self.assertIn('to get 190 matching species', instructions.text)
        apply_button.click()
        self.wait_on_species(unknowns + 190)
        self.assertEqual(sidebar_value_span.text, '1 m')

    def test_length_filter_display_on_page_load(self):
        self.get('/')  # to start fresh and prevent partial reload
        self.get('/simple/non-monocots/remaining-non-monocots/'
                 '#_filters=family,genus,plant_height_rn'
                 '&plant_height_rn=5000')
        unknowns = 18

        wait = 30  # Big subgroup, wait longer
        try:
            self.wait_on_species(unknowns + 9, seconds=wait)
        except AssertionError:
            # Give it a second chance - sometimes "499 species" flashes
            # up briefly before the filtered value kicks in.
            time.sleep(5.0)
            self.wait_on_species(unknowns + 9, seconds=wait)

        sidebar_value_span = self.css1('#plant_height_rn .value')
        self.assertEqual(sidebar_value_span.text, '5000 mm')

    def test_plant_preview_popup_appears(self):
        d = self.get('/simple/ferns/lycophytes')
        self.wait_on_species(18)
        time.sleep(0.5)   # Wait a bit before proceeding
        self.css1('#intro-overlay .continue').click()
        plant_links = self.css('.plant-list .plant button')
        self.assertTrue(len(plant_links) > 0)
        link = self.css(
            '.plant-list button[data-species="Dendrolycopodium dendroideum"]'
            )[0]
        link.click()
        POPUP_HEADING_CSS = '#sb-player .modal-wrap .inner h3'
        self.wait_on(5, self.css1, POPUP_HEADING_CSS)
        heading = self.css1(POPUP_HEADING_CSS).text
        self.assertEqual(
            'Dendrolycopodium dendroideum — prickly tree-clubmoss',
            heading)

    def test_plant_preview_popup_shows_same_image_as_page(self):

        # Verify that the initial photo for a plant preview popup is the
        # same one that is showing on the page. (If the photo is missing
        # on the page, it doesn't matter which one the popup shows first.)

        d = self.get('/simple/ferns/lycophytes')
        self.wait_on_species(18)
        time.sleep(0.5)   # Wait a bit before proceeding
        self.css1('#intro-overlay .continue').click()
        plant_links = self.css('.plant-list .plant button')
        self.assertTrue(len(plant_links) > 0)
        linked_images = self.css('.plant-list .plant button img')
        self.assertTrue(len(linked_images) > 0)
        link = self.css(
            '.plant-list button[data-species="Dendrolycopodium dendroideum"]'
            )[0]
        link.click()
        clicked_image = linked_images[0].get_attribute('src').split('/')[-1]
        POPUP_HEADING_CSS = '#sb-player div.modal-wrap div.inner h3'
        self.wait_on(5, self.css1, POPUP_HEADING_CSS)
        time.sleep(0.5)   # Wait a bit before proceeding
        popup_images = self.css('#sb-player .img-gallery .images img')
        self.assertTrue(len(popup_images) > 0)
        popup_image = popup_images[0].get_attribute('src').split('/')[-1]
        self.assertEqual(popup_image, clicked_image)


class SearchSuggestionsFunctionalTests(FunctionalTestCase):
    SEARCH_INPUT_CSS = '#search input'
    SEARCH_MENU_CSS = '#search .suggester-menu:not(.hidden)'
    SEARCH_SUGGESTIONS_CSS = '#search .suggester-menu li'

    def test_search_suggestions_menu_appears_on_home_page(self):
        self.get('/')
        search_input = self.css1(self.SEARCH_INPUT_CSS)
        search_input.send_keys('a')
        # Verify that the menu becomes visible.
        self.wait_on(5, self.css1, self.SEARCH_MENU_CSS)
        menu = self.css1(self.SEARCH_MENU_CSS)
        self.assertTrue(menu)
        # Verify that the menu contains suggestions.
        suggestions = self.css(self.SEARCH_SUGGESTIONS_CSS)
        self.assertTrue(len(suggestions) == 10)

    # TODO: test that the menu appears on other pages besides Home

    def _get_suggestions(self, query, compare_exact=True):
        self.hide_django_debug_toolbar()

        search_input = self.css1(self.SEARCH_INPUT_CSS)
        search_input.click()
        search_input.clear()

        keys_to_send = query
        if not compare_exact:
            # Enter all but the last letter of the query string because we
            # exclude exact matches from the suggestions list. For example,
            # by excluding the last letter, we can check that typing 'dogwoo'
            # returns 'dogwood' as a suggestion.
            keys_to_send = query[:-1]
        search_input.send_keys(keys_to_send)

        time.sleep(2.5)

        menu = None
        try:
            # Wait for the menu. In the case of no suggestions at all,
            # the menu will disappear after briefly appearing as the
            # first few characters of the suggestion are keyed in.
            self.wait_on(1, self.css1, self.SEARCH_MENU_CSS)
            menu = self.css1(self.SEARCH_MENU_CSS)
        except NoSuchElementException:
            pass

        if menu:
            # Wait until the suggestions menu is finished updating, to avoid
            # "stale" elements that cannot be examined.
            MAX_TRIES = 50   # prevent infinite loop if no suggestions
            suggestion_items = []
            tries = 0
            while suggestion_items == [] and tries < MAX_TRIES:
                suggestion_list_items = self.css(self.SEARCH_SUGGESTIONS_CSS)
                try:
                    # Try getting all the items' text, which will trigger
                    # an exception if any of them are stale.
                    suggestion_items = [item.text
                                        for item in suggestion_list_items]
                    tries += 1
                except StaleElementReferenceException:
                    pass

        return suggestion_items

    def _suggestion_exists(self, query):
        # Report whether a given query string has the potential to appear
        # in the suggestions menu.
        suggestions = self._get_suggestions(query, compare_exact=False)
        suggestion_exists = False
        for suggestion in suggestions:
            if suggestion == query:
                suggestion_exists = True
                break
        if not suggestion_exists:
            print('Search suggestion does not exist: ', query)

        return suggestion_exists

    def _suggestions_found(self, test_suggestions):
        suggestions_found = []
        for test_suggestion in test_suggestions:
            self.get('/')
            if self._suggestion_exists(test_suggestion):
                suggestions_found.append(test_suggestion)
        return sorted(suggestions_found)

    # Tests for names and words from around the core models

    def test_family_scientific_name_suggestions_exist(self):
        SUGGESTIONS = ['sapindaceae', 'adoxaceae']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    # TODO when data available: Test for plant family common name

    def test_genus_scientific_name_suggestions_exist(self):
        SUGGESTIONS = ['quercus', 'viburnum']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    # TODO when data available: Test for genus common name

    def test_plant_scientific_name_suggestions_exist(self):
        SUGGESTIONS = ['acer rubrum', 'viburnum acerifolium']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_plant_common_name_suggestions_exist(self):
        SUGGESTIONS = ['red maple', 'maple-leaved viburnum']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_plant_synonym_suggestions_exist(self):
        SUGGESTIONS = ['acer violaceum', 'negundo aceroides ssp. violaceum']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_plant_group_suggestions_exist(self):
        SUGGESTIONS = ['woody plants', 'ferns']   # PileGroup names
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_plant_subgroup_suggestions_exist(self):
        SUGGESTIONS = ['woody gymnosperms', 'lycophytes']   # Pile names
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_glossary_term_suggestions_exist(self):
        SUGGESTIONS = ['acuminate', 'pinnately compound']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_character_friendly_name_suggestions_exist(self):
        SUGGESTIONS = ['hairs on underside of leaf blade', 'seed length']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    # Test for the name of the Simple Key feature

    def test_simple_key_feature_name_suggestions_exist(self):
        SUGGESTIONS = ['simple key', 'plant identification']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    # Tests for each of the Simple Key plant groups

    def test_simple_key_woody_plants_suggestions_exist(self):
        # TODO: the current fuzzy suggestions querying with regular
        # expressions to help with typos does not end up returning
        # the search suggestion 'trees'. Fix to include 'trees' below.
        # Also, lianas only appears on typing 'li'; after that, other
        # things take over, again, probably due to fuzzy suggestions.
        # Fix so that with 'lian', 'lianas' overrule 'lance-shaped...'
        SUGGESTIONS = ['woody plants', 'shrubs', 'sub-shrubs']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_aquatic_plants_suggestions_exist(self):
        SUGGESTIONS = ['aquatic plants']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_grasslike_plants_suggestions_exist(self):
        SUGGESTIONS = ['grass-like plants', 'grasses', 'sedges',
                       'narrow leaves']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_orchids_and_related_plants_suggestions_exist(self):
        SUGGESTIONS = ['orchids', 'lilies', 'irises', 'aroids']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_ferns_suggestions_exist(self):
        SUGGESTIONS = ['ferns', 'horsetails', 'quillworts']
        # The suggestion 'lycopods' is in the database, but happens to not
        # come up due many other suggestions that begin with 'lycopod',
        # so excluding here.
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_other_flowering_plants_suggestions_exist(self):
        SUGGESTIONS = ['flowering dicots']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    # Tests for each of the Simple Key plant subgroups

    def test_simple_key_angiosperms_suggestions_exist(self):
        SUGGESTIONS = ['broad-leaved woody plants']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_gymnosperms_suggestions_exist(self):
        SUGGESTIONS = ['needle-leaved woody plants']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_non_thalloid_aquatic_suggestions_exist(self):
        SUGGESTIONS = ['water plants', 'milfoils', 'watershields',
                       'bladderworts', 'submerged plants']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_thalloid_aquatic_suggestions_exist(self):
        SUGGESTIONS = ['tiny water plants', 'duckweeds']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_sedges_suggestions_exist(self):
        SUGGESTIONS = ['sedges']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_true_grasses_suggestions_exist(self):
        SUGGESTIONS = ['true grasses', 'poaceae']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_remaining_graminoids_suggestions_exist(self):
        SUGGESTIONS = ['grass-like plants', 'bulrushes', 'rushes',
                       'cat-tails', 'narrow-leaved plants']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_orchids_suggestions_exist(self):
        SUGGESTIONS = ['orchids']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_non_orchid_monocots_suggestions_exist(self):
        SUGGESTIONS = ['irises', 'lilies', 'aroids', 'monocots']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_true_ferns_suggestions_exist(self):
        SUGGESTIONS = ['true ferns', 'ferns', 'moonworts', "adder's-tongues"]
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_lycophytes_suggestions_exist(self):
        SUGGESTIONS = ['clubmosses', 'quillworts']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_equisetaceae_suggestions_exist(self):
        SUGGESTIONS = ['horsetails', 'scouring-rushes']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_composites_suggestions_exist(self):
        SUGGESTIONS = ['daisies', 'goldenrods', 'aster family plants']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    def test_simple_key_remaining_non_monocots_suggestions_exist(self):
        SUGGESTIONS = ['flowering dicots']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    # Test for the 'generic' portion of common names, i.e, 'dogwood'
    # from a common name like 'silky dogwood'

    def test_generic_common_name_suggestions_exist(self):
        SUGGESTIONS = ['ground-cedar', 'spleenwort', 'spruce', 'juniper',
                       'bellwort', 'dogwood', 'american-aster', 'thistle',
                       'phlox', 'barren-strawberry']
        self.assertEqual(self._suggestions_found(SUGGESTIONS),
                         sorted(SUGGESTIONS))

    # Verify that exact matches are excluded, i.e., a suggestion for the
    # full string typed will not appear

    def test_exact_matches_are_excluded(self):
        queries = ['dogwood', 'viburnum']
        self.get('/')
        for query in queries:
            suggestions = self._get_suggestions(query)
            self.assertFalse(query in suggestions)

    def test_suggestions_can_also_match_anywhere_in_string(self):
        # Verify that although we first try matching suggestions that
        # start with the query, if not a lot of those are found we then
        # add suggestions that match anywhere in the string.
        query = 'hyssop'
        self.get('/')
        suggestions = self._get_suggestions(query)
        self.assertEqual(len(suggestions), 10)
        suggestions_that_match_at_start = [suggestion
                                           for suggestion in suggestions
                                           if suggestion.startswith(query)]
        self.assertTrue(len(suggestions_that_match_at_start) > 0)
        suggestions_that_match_anywhere = [suggestion
                                           for suggestion in suggestions
                                           if suggestion.find(query) > 0]
        self.assertTrue(len(suggestions_that_match_anywhere) > 0)


class FamilyFunctionalTests(FunctionalTestCase):

    def test_family_page_has_glossarized_description(self):
        self.get('/families/lycopodiaceae/')
        # (This redirects to /family/lycopodiaceae/)
        description = self.css('#main p.description')
        self.assertTrue(len(description))
        self.assertTrue(len(description[0].text) > 0)
        GLOSSARY_ITEMS_CSS = '#main p.description .gloss'
        self.wait_on(5, self.css1, GLOSSARY_ITEMS_CSS)
        glossary_items = self.css(GLOSSARY_ITEMS_CSS)
        self.assertTrue(len(glossary_items))

    def test_family_page_has_link_to_dkey(self):
        self.get('/families/lycopodiaceae/')
        # (This redirects to /family/lycopodiaceae/)
        key_link = self.css('#main .visit-dkey a')
        self.assertTrue(len(key_link))
        self.assertTrue(key_link[0].get_attribute('href').endswith(
            '/dkey/lycopodiaceae/'))

    @unittest.skip('Looks like there used to be a simple key link too?')
    def test_family_page_has_link_to_key(self):
        self.get('/families/lycopodiaceae/')
        # (This redirects to /family/lycopodiaceae/)
        key_link = self.css('#main a.family-genera-btn')
        self.assertTrue(len(key_link))
        self.assertTrue(key_link[0].get_attribute('href').endswith(
            '/ferns/lycophytes/#family=Lycopodiaceae'))


class GenusFunctionalTests(FunctionalTestCase):

    def test_genus_page_has_glossarized_description(self):
        self.get('/genera/dendrolycopodium/')
        # (Redirects to /genus/dendrolycopodium/)
        description = self.css('#main p.description')
        self.assertTrue(len(description))
        self.assertTrue(len(description[0].text) > 0)
        GLOSSARY_ITEMS_CSS = '#main p.description .gloss'
        self.wait_on(5, self.css1, GLOSSARY_ITEMS_CSS)
        glossary_items = self.css(GLOSSARY_ITEMS_CSS)
        self.assertTrue(len(glossary_items))

    def test_genus_page_has_link_to_dkey(self):
        self.get('/genera/dendrolycopodium/')
        # (Redirects to /genus/dendrolycopodium/)
        key_link = self.css('#main .visit-dkey a')
        self.assertTrue(len(key_link))
        self.assertTrue(key_link[0].get_attribute('href').endswith(
            '/dkey/dendrolycopodium/'))

    @unittest.skip('Looks like there used to be a simple key link too?')
    def test_genus_page_has_link_to_key(self):
        self.get('/genera/dendrolycopodium/')
        # (Redirects to /genus/dendrolycopodium/)
        key_link = self.css('#main a.genus-species-btn')
        self.assertTrue(len(key_link))
        self.assertTrue(key_link[0].get_attribute('href').endswith(
            '/ferns/lycophytes/#genus=Dendrolycopodium'))


class GlossarizerFunctionalTests(FunctionalTestCase):
    # Tests that verify that portions of the site have any glossary
    # terms highlighted and made into pop-up links.

    def test_glossarized_groups_page(self):
        self.get('/simple/')
        # Wait a bit for the glossarizer to finish.
        self.wait_on(5, self.css1, '.key-char + p .gloss')
        glossarized_key_characteristics = self.css('.key-char + p .gloss')
        self.assertTrue(len(glossarized_key_characteristics))
        self.wait_on(5, self.css1, '.exceptions + p .gloss')
        glossarized_exceptions = self.css('.exceptions + p .gloss')
        self.assertTrue(len(glossarized_exceptions))

    def test_glossarized_subgroups_pages(self):
        subgroup_slugs = ['ferns', 'woody-plants', 'graminoids',
                          'aquatic-plants', 'monocots', 'non-monocots']
        for slug in subgroup_slugs:
            self.get('/%s/' % slug)
            # Wait a bit for the glossarizer to finish.
            self.wait_on(5, self.css1, '.key-char + p .gloss')
            glossarized_key_characteristics = self.css('.key-char + p .gloss')
            self.assertTrue(len(glossarized_key_characteristics))
            if slug != 'ferns':  # Ferns: no words glossarized in Exceptions
                self.wait_on(5, self.css1, '.exceptions + p .gloss')
                glossarized_exceptions = self.css('.exceptions + p .gloss')
                self.assertTrue(len(glossarized_exceptions))

    def test_glossarized_species_page(self):
        self.get('/ferns/lycophytes/dendrolycopodium/dendroideum/')
        # Wait a bit for the glossarizer to finish.
        self.wait_on(5, self.css1, '.lookalikes')
        self.assertTrue(len(self.css('.lookalikes')))   # Lookalikes
        self.assertTrue(len(self.css('#facts p')))   # Facts About
        self.assertTrue(len(self.css('#chars dl')))
        self.assertTrue(len(self.css('#status dl')))  # Dist./Cons. Status



class SpeciesFunctionalTests(FunctionalTestCase):

    def _photos_have_expected_caption_format(self, species_page_url):
        # For a species page, make sure the plant photos have the expected
        # format for title/alt text that gets formatted on the fly atop 
        # each photo when it is viewed large. The text should contain a
        # title, image type, contributor, copyright holder. It can also
        # optionally have a "source" note at the end.
        REGEX_PATTERN = '.*: .*\. ~ By .*\. ~ Copyright .*\s+.( ~ .\s+)?'
        self.get(species_page_url)
        links = self.css('#species-images a')
        self.assertTrue(len(links))
        for link in links:
            title = link.get_attribute('title')
            self.assertTrue(re.match(REGEX_PATTERN, title))
        images = self.css('#species-images a img')
        self.assertTrue(len(images))
        for image in images:
            alt_text = image.get_attribute('alt')
            self.assertTrue(re.match(REGEX_PATTERN, alt_text))

    # TODO: there's a helper function but no tests for this.
    # Were there ever tests for it?


class CharacterValueImagesFunctionalTests(FunctionalTestCase):

    def _character_value_images_exist(self, page_url, character_short_name,
                                      character_value_image_ids, seconds=15):
        prevent_intro_overlay = '_view=photos'
        delimeter = '&' if ('#' in page_url) else '#'
        self.get(page_url + delimeter + prevent_intro_overlay)

        # Click on a question that has character value images.
        self.wait_on(seconds, self.css1, 'li#habitat_general')
        question_css = 'li#%s' % character_short_name
        self.wait_on(seconds, self.css1, question_css)
        self.css1(question_css).click()

        # Verify the HTML for the images expected in the working area.
        self.wait_on(seconds, self.css1, '.choices')
        for image_id in character_value_image_ids:
            image_css = '.choices img#%s' % image_id
            self.assertTrue(self.css1(image_css))

    def test_woody_angiosperms_character_value_images_exist(self):
        self._character_value_images_exist(
            '/woody-plants/woody-angiosperms/',
            'plant_habit_wa',   # Q: "Growth form?"
            ['liana', 'shrub-subshrub-wa', 'tree'])

    def test_woody_gymnosperms_character_value_images_exist(self):
        self._character_value_images_exist(
            '/woody-plants/woody-gymnosperms/',
            'habit_wg',   # Q: "Growth form?"
            ['gymnosperm-habit-shrub', 'gymnosperm-habit-tree'])

    def test_non_thalloid_aquatic_character_value_images_exist(self):
        self._character_value_images_exist(
            '/aquatic-plants/non-thalloid-aquatic/',
            'leaf_disposition_ap',   # Q: "Leaf position?"
            ['leaves-some-floating-ap', 'leaves-all-submersed-ap'])

    def test_thalloid_aquatic_character_value_images_exist(self):
        self._character_value_images_exist(
            '/aquatic-plants/thalloid-aquatic/',
            'root_presence_ta',   # Q: "Roots?"
            ['roots-none-ta', 'roots-two-or-more-ta', 'roots-one-ta'])

    def test_carex_character_value_images_exist(self):
        self._character_value_images_exist(
            '/graminoids/carex/',
            'perigynia_indument_ca',   # Q: "Fruit texture?"
            ['carex-perigynium-hairy', 'carex-perigynium-smooth'])

    def test_poaceae_character_value_images_exist(self):
        self._character_value_images_exist(
            '/graminoids/poaceae/',
            'inflorescence_branches_general_po',# Q: "Inflorescence branches?"
            ['inflo-branch-present-po', 'inflo-branch-no-po'])

    def test_remaining_graminoids_character_value_images_exist(self):
        self._character_value_images_exist(
            '/graminoids/remaining-graminoids/',
            'stem_cross-section_rg',   # Q: "Stem shape in cross-section?"
            ['stem-triangular-rg', 'stem-terete-rg'])

    def test_orchid_monocots_character_value_images_exist(self):
        self._character_value_images_exist(
            '/monocots/orchid-monocots/',
            'leaf_arrangement_om',   # Q: "Leaf arrangement?"
            ['foliage-alternate-om', 'foliage-opposite-om', 'basal-leaves-om',
             'foliage-leaves-absent-om', 'foliage-whorled-om'])

    def test_non_orchid_monocots_character_value_images_exist(self):
        self._character_value_images_exist(
            '/monocots/non-orchid-monocots/',
            'leaf_arrangement_nm',   # Q: "Leaf arrangement?"
            ['leaf-one-per-node-nm', 'leaf-two-per-node-nm',
             'leaves-basal-nm', 'leaf-three-per-node-nm'])

    def test_monilophytes_character_value_images_exist(self):
        self._character_value_images_exist(
            '/ferns/monilophytes/',
            'leaf_blade_morphology_mo',   # Q: "Leaf divisions?"
            ['fern-once-compound', # 7 Feb 2012: missing image for "lobed"
             'fern-blade-simple', 'fern-thrice-compound',
             'fern-twice-compound'])

    def test_lycophytes_character_value_images_exist(self):
        self._character_value_images_exist(
            '/ferns/lycophytes/',
            'horizontal_shoot_position_ly',   # Q: "Horizontal stem?"
            ['stem-on-surface', 'stem-subterranean'])

    def test_equisetaceae_character_value_images_exist(self):
        self._character_value_images_exist(
            '/ferns/equisetaceae/',
            'aerial_stem_habit_eq',   # Q: "Stem form?"
            ['equisetum-curved-stem', 'equisetum-straight-stem'])

    def test_composites_character_value_images_exist(self):
        self._character_value_images_exist(
            '/non-monocots/composites/',
            'leaf_arrangement_co',   # Q: "Leaf arrangement?"
            ['leaf-one-per-node-co', 'leaf-two-per-node-co',
             'leaves-basal-co', 'leaf-three-per-node-co'])

    def test_remaining_non_monocots_character_value_images_exist(self):
        self._character_value_images_exist(
            '/non-monocots/remaining-non-monocots/',
            'leaf_type_general_rn',   # Q: "Leaf type?"
            ['leaf-type-compound-rn', 'leaf-type-simple-rn'])


class PlantPreviewCharactersFunctionalTests(FunctionalTestCase):

    MIN_EXPECTED_CHARACTERS = 4   # Includes 2 common ones: Habitat, State
    GROUPS = {
        'woody-angiosperms': 'woody-plants',
        'woody-gymnosperms': 'woody-plants',
        'non-thalloid-aquatic': 'aquatic-plants',
        'thalloid-aquatic': 'aquatic-plants',
        'carex': 'graminoids',
        'poaceae': 'graminoids',
        'remaining-graminoids': 'graminoids',
        'orchid-monocots': 'monocots',
        'non-orchid-monocots': 'monocots',
        'monilophytes': 'ferns',
        'lycophytes': 'ferns',
        'equisetaceae': 'ferns',
        'composites': 'non-monocots',
        'alternate-remaining-non-monocots': 'non-monocots',
        'non-alternate-remaining-non-monocots': 'non-monocots',
        }
    SPECIES = {
        'woody-angiosperms': ['Acer negundo', 'Ilex glabra'],
        'woody-gymnosperms': ['Abies balsamea',], # 'Picea rubens'],
        'non-thalloid-aquatic': ['Alisma subcordatum', 'Najas flexilis'],
        'thalloid-aquatic': ['Lemna minor', 'Spirodela polyrrhiza'],
        'carex': ['Carex albicans', 'Carex limosa'],
        'poaceae': ['Agrostis capillaris', 'Festuca rubra'],
        'remaining-graminoids': ['Bolboschoenus fluviatilis',
                                 'Juncus tenuis'],
        'orchid-monocots': ['Arethusa bulbosa', 'Isotria verticillata'],
        'non-orchid-monocots': ['Hypoxis hirsuta', 'Iris versicolor'],
        'monilophytes': ['Athyrium angustum', 'Cystopteris tenuis'],
        'lycophytes': ['Dendrolycopodium dendroideum', 'Isoetes echinospora'],
        'equisetaceae': ['Equisetum arvense', 'Equisetum palustre'],
        'composites': ['Achillea millefolium', 'Packera obovata'],
        'alternate-remaining-non-monocots': ['Abutilon theophrasti',
            'Nelumbo lutea'],
        'non-alternate-remaining-non-monocots': ['Agalinis maritima',
            'Galium palustre'],
        # Why does 'Acorus americanus', in alternate-remaining-non-monocots,
        # only have 2 attributes?
        }

    # Plant subgroups pages tests: the "plant preview" popups should
    # contain the expected characters.

    PLANT_PREVIEW_LIST_ITEMS_CSS = '#sb-player .details dl'
    PLANT_PREVIEW_ITEM_CHAR_NAME_CSS = '#sb-player .details dl dt'
    PLANT_PREVIEW_ITEM_CHAR_VALUE_CSS = '#sb-player .details dl dd'
    CLOSE_LINK_CSS = '#sb-nav-close'

    def _get_subgroup_page(self, subgroup):
        seconds = 16   # Long max. time to handle big plant subgroups
        subgroup_page_url = '/%s/%s/' % (self.GROUPS[subgroup], subgroup)
        page = self.get(subgroup_page_url)
        time.sleep(0.5)   # Wait a bit for results finish loading
        self.hide_django_debug_toolbar()
        self.wait_on(10, self.css1, 'div.plant.in-results')
        #self.wait_on(seconds, self.css1, '#exposeMask')
        self.css1('#intro-overlay .continue').click()
        self.wait_on(seconds, self.css1, 'div.plant.in-results')
        return page

    # Test that characters are present for several species, and that the
    # characters appear to be formatted as expected.
    def _preview_popups_have_characters(self, subgroup):
        page = self._get_subgroup_page(subgroup)
        time.sleep(0.5)   # Wait a bit for results finish loading
        self.hide_django_debug_toolbar()
        species = self.SPECIES[subgroup]
        for s in species:
            #species_link = page.find_element(By.PARTIAL_LINK_TEXT, s)
            xpath =  '//button[@data-species="' + s + '"]'
            print('*** xpath:', xpath)
            species_button = page.find_element(By.XPATH, xpath)
            print('*** species_button:', species_button)
            time.sleep(2)   # Wait a bit for animation to finish
            species_button.click()
            self.wait_on(13, self.css1, self.PLANT_PREVIEW_LIST_ITEMS_CSS)
            list_items = self.css(self.PLANT_PREVIEW_LIST_ITEMS_CSS)
            self.assertTrue(len(list_items))
            self.assertTrue(len(list_items) >= self.MIN_EXPECTED_CHARACTERS)
            self.css1(self.CLOSE_LINK_CSS).click()

    # Test a single species, including its expected character and value.
    def _preview_popup_has_characters(self, subgroup, species,
                                      expected_name, expected_values):
        page = self._get_subgroup_page(subgroup)
        time.sleep(0.5)   # Wait a bit for results finish loading
        self.hide_django_debug_toolbar()
        #species_link = page.find_element(By.PARTIAL_LINK_TEXT, species)
        xpath =  '//button[@data-species="' + species + '"]'
        print('*** xpath:', xpath)
        species_button = page.find_element(By.XPATH, xpath)
        time.sleep(2)   # Wait a bit for animation to finish
        species_button.click()
        self.wait_on(13, self.css1, self.PLANT_PREVIEW_LIST_ITEMS_CSS)
        list_items = self.css(self.PLANT_PREVIEW_LIST_ITEMS_CSS)
        char_names = self.css(self.PLANT_PREVIEW_ITEM_CHAR_NAME_CSS)
        char_values = self.css(self.PLANT_PREVIEW_ITEM_CHAR_VALUE_CSS)
        self.assertTrue(len(list_items))
        self.assertTrue(len(list_items) >= self.MIN_EXPECTED_CHARACTERS)
        expected_item_found = False
        for index, list_item in enumerate(list_items):
            char_name = char_names[index]
            char_value = char_values[index]
            actual_values = []
            ul_items = char_value.find_elements(By.CSS_SELECTOR, 'li')
            if len(ul_items) == 0:
                # Single character value.
                actual_values.append(char_value.text)
            else:
                # Multiple character values.
                for ul_item in ul_items:
                    actual_values.append(ul_item.text)
            if char_name.text == expected_name:
                expected_item_found = True
                for expected_value in expected_values:
                    self.assertIn(expected_value, actual_values)
                break
        if not expected_item_found:
            print('%s: Expected item not found: %s %s' % (
                species, expected_name, expected_values))
        self.assertTrue(expected_item_found)
        self.css1(self.CLOSE_LINK_CSS).click()

    def test_woody_angiosperms_preview_popups_have_characters(self):
        self._preview_popups_have_characters('woody-angiosperms')

    def test_woody_gymnosperms_preview_popups_have_characters(self):
        self._preview_popups_have_characters('woody-gymnosperms')

    def test_non_thalloid_aquatic_preview_popups_have_characters(self):
        self._preview_popups_have_characters('non-thalloid-aquatic')

    def test_thalloid_aquatic_preview_popups_have_characters(self):
        self._preview_popups_have_characters('thalloid-aquatic')

    def test_carex_preview_popups_have_characters(self):
        self._preview_popups_have_characters('carex')

    def test_poaceae_preview_popups_have_characters(self):
        self._preview_popups_have_characters('poaceae')

    def test_remaining_graminoids_preview_popups_have_characters(self):
        self._preview_popups_have_characters('remaining-graminoids')

    def test_orchid_monocots_preview_popups_have_characters(self):
        self._preview_popups_have_characters('orchid-monocots')

    def test_non_orchid_monocots_preview_popups_have_characters(self):
        self._preview_popups_have_characters('non-orchid-monocots')

    def test_monilophytes_preview_popups_have_characters(self):
        self._preview_popups_have_characters('monilophytes')

    def test_lycophytes_preview_popups_have_characters(self):
        self._preview_popups_have_characters('lycophytes')

    def test_equisetaceae_preview_popups_have_characters(self):
        self._preview_popups_have_characters('equisetaceae')

    def test_composites_preview_popups_have_characters(self):
        self._preview_popups_have_characters('composites')

    def test_alternate_remaining_non_monocots_preview_popups_have_characters(self):
        self._preview_popups_have_characters('alternate-remaining-non-monocots')

    def test_non_alternate_remaining_non_monocots_preview_popups_have_characters(self):
        self._preview_popups_have_characters('non-alternate-remaining-non-monocots')

    # Plant preview popups: Verify some expected characters and values.
    def test_plant_preview_popups_have_expected_values(self):
        values = [
            ('non-thalloid-aquatic', 'Elatine minima',
             'Leaf blade length', ['0.7–5 mm']),
            ('non-thalloid-aquatic', 'Brasenia schreberi',
             'Leaf blade length', ['35–135 mm']),
            ('carex', 'Carex aquatilis',
             'Leaf blade width', ['2.5–8 mm']),
            ('non-thalloid-aquatic', 'Elatine minima',
             'Petal or sepal number',
             ['there are three petals, sepals or tepals in the flower',
              'there are two petals, sepals or tepals in the flower']),
            ]
        for subgroup, species, expected_name, expected_values in values:
            self._preview_popup_has_characters(subgroup, species,
                                               expected_name, expected_values)

    # Species pages tests: The same "plant preview" characters should
    # appear in the Characteristics section of the page, below the
    # heading and above the expandable list of all characters.

    def _species_pages_have_characters(self, subgroup):
        species = self.SPECIES[subgroup]
        for s in species:
            species_page_url = '/species/%s/' % s.lower().replace(' ', '/')
            self.get(species_page_url)
            list_items = self.css('.characteristics dl')
            self.assertTrue(len(list_items))
            self.assertTrue(len(list_items) >= self.MIN_EXPECTED_CHARACTERS)

    def test_woody_angiosperms_species_pages_have_characters(self):
        self._species_pages_have_characters('woody-angiosperms')

    def test_woody_gymnosperms_species_pages_have_characters(self):
        self._species_pages_have_characters('woody-gymnosperms')

    def test_non_thalloid_aquatic_species_pages_have_characters(self):
        self._species_pages_have_characters('non-thalloid-aquatic')

    def test_thalloid_aquatic_species_pages_have_characters(self):
        self._species_pages_have_characters('thalloid-aquatic')

    def test_carex_species_pages_have_characters(self):
        self._species_pages_have_characters('carex')

    def test_poaceae_species_pages_have_characters(self):
        self._species_pages_have_characters('poaceae')

    def test_remaining_graminoids_species_pages_have_characters(self):
        self._species_pages_have_characters('remaining-graminoids')

    def test_orchid_monocots_species_pages_have_characters(self):
        self._species_pages_have_characters('orchid-monocots')

    def test_non_orchid_monocots_species_pages_have_characters(self):
        self._species_pages_have_characters('non-orchid-monocots')

    def test_monilophytes_species_pages_have_characters(self):
        self._species_pages_have_characters('monilophytes')

    def test_lycophytes_species_pages_have_characters(self):
        self._species_pages_have_characters('lycophytes')

    def test_equisetaceae_species_pages_have_characters(self):
        self._species_pages_have_characters('equisetaceae')

    def test_composites_species_pages_have_characters(self):
        self._species_pages_have_characters('composites')

    def test_alternate_remaining_non_monocots_species_pages_have_characters(self):
        self._species_pages_have_characters('alternate-remaining-non-monocots')

    def test_non_alternate_remaining_non_monocots_species_pages_have_characters(self):
        self._species_pages_have_characters('non-alternate-remaining-non-monocots')

    # Verify there are no duplicate characters in the initially-visible
    # "brief" Characteristics section on the species page.
    def test_species_page_has_no_duplicate_brief_characteristics(self):
        species = ['Elatine minima', 'Eleocharis acicularis',
                   'Eleocharis robbinsii', 'Alisma subcordatum',
                   'Sagittaria cuneata', 'Utricularia intermedia']
        for s in species:
            self.get('/species/%s/' % s.replace(' ', '/').lower())
            self.hide_django_debug_toolbar()
            list_items = self.css('#chars .characteristics dt')
            character_names = []
            for list_item in list_items:
                character_name = list_item.text
                character_names.append(character_name)
            self.assertTrue(len(character_names) > 0)
            self.assertEqual(len(character_names), len(set(character_names)))


class ResultsPageStateFunctionalTests(FunctionalTestCase):

    # Tests for:
    # - restoring the results page state from a URL
    # - saving the results page state to URL and cookie
    # - "undo" of filtering choices via Back button

    def test_filters_load_with_no_hash(self):
        page = self.get('/ferns/lycophytes/')
        wait = WebDriverWait(self.driver, 10)
        element = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, 'div.plant.in-results')))
        self.css1('#intro-overlay .continue').click()
        time.sleep(0.5)   # Wait a bit before proceeding
        self.assertTrue(page.find_element(By.XPATH,
            '//li/button/span/*[text()="Habitat"]'))  # glossarized: extra el.
        self.assertTrue(page.find_element(By.XPATH,
            '//li/button/span[text()="New England state"]'))

    def test_filters_load_from_url_hash(self):
        # Although only two filters are specified on the URL hash, the
        # entire list of default filters will come up in the UI, including
        # these two hash-specified filters. This is OK now because the
        # user can no longer delete filters from the UI as they once
        # could. Actual URLs in the UI consist of the entire list of
        # default filters followed by any "Get More Choices" filters the
        # user has loaded.
        #
        # Family and genus filters are always present so do not need to
        # be included in the URL. However, they were present in the URL
        # previously, so make sure the site still properly ignores them.
        url = ('/ferns/lycophytes/#_filters=habitat_general,'
               'state_distribution,family,genus')
        page = self.get(url)
        wait = WebDriverWait(self.driver, 10)
        element = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, 'div.plant.in-results')))
        # When setting up the page from the URL hash, there is no intro
        # overlay, so no need to wait for it as usual. But we do have to
        # wait on glossarization, so:
        element = wait.until(EC.presence_of_element_located((By.XPATH,
            '//li/button/span/*[text()="Habitat"]'))) # glossarized: extra el.
        # Then it is safe to:
        self.assertTrue(page.find_element(By.XPATH,
            '//li/button/span[text()="New England state"]'))

    def test_set_family_from_url_hash(self):
        url = ('/ferns/lycophytes/#_filters=habitat_general,'
               'state_distribution&family=Isoetaceae')
        page = self.get(url)
        wait = WebDriverWait(self.driver, 10)
        element = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, 'div.plant.in-results')))
        # Verify the species are filtered after waiting a bit.
        x1 = '//span[@class="species-count" and text()="3"]'
        x2 = '//select/option[@selected="selected" and @value="Isoetaceae"]'
        element = wait.until(EC.presence_of_element_located((By.XPATH, x1)))
        element = wait.until(EC.presence_of_element_located((By.XPATH, x2)))

    def test_set_genus_from_url_hash(self):
        url = ('/ferns/lycophytes/#_filters=habitat_general,'
               'state_distribution&genus=Selaginella')
        page = self.get(url)
        wait = WebDriverWait(self.driver, 10)
        element = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, 'div.plant.in-results')))
        # Verify the species are filtered after waiting a bit.
        x1 = '//span[@class="species-count" and text()="2"]'
        x2 = '//select/option[@selected="selected" and @value="Selaginella"]'
        element = wait.until(EC.presence_of_element_located((By.XPATH, x1)))
        element = wait.until(EC.presence_of_element_located((By.XPATH, x2)))


class SearchFunctionalTests(FunctionalTestCase):

    def test_results(self):
        page = self.get('/search/?q=acer')
        results = self.css('#search-results-list li')
        self.assertEqual(len(results), 10)

    def test_maximum_paging_links(self):
        MAX_PAGES = 10
        expected_num_items = MAX_PAGES + 1   # add for Next link
        page = self.get('/search/?q=simple+key')
        paging_list_items = self.css('.search-navigation ul li')
        self.assertEqual(len(paging_list_items), expected_num_items)

    def test_empty_search_returns_no_results(self):
        page = self.get('/search/?q=')
        heading = self.css1('h1').text
        self.assertEqual('No results for', heading)

    def test_missing_query_string_returns_no_results(self):
        page = self.get('/search/')
        heading = self.css1('h1').text
        self.assertEqual('No results for', heading)

    def test_search_results_page_has_navigation_links(self):
        d = self.get('/search/?q=carex&page=2')
        nav_links = self.css('.search-navigation a')
        self.assertTrue(len(nav_links) >= 5)
        self.assertEqual('← Previous', nav_links[0].text)
        self.assertEqual('Next →', nav_links[-1].text)

    def _result_links(self):
        return self.css('#search-results-list li a')

    def test_search_results_page_common_name_finds_correct_plant(self):
        self.get('/search/?q=christmas+fern')
        result_links = self._result_links()
        self.assertTrue(len(result_links))
        plant_found = False
        for result_link in result_links:
            url_parts = result_link.get_attribute('href').split('/')
            species = ' '.join(url_parts[-3:-1]).capitalize()
            if species == 'Polystichum acrostichoides':
                plant_found = True
                break
        self.assertTrue(plant_found)

    def _has_icon(self, url_substring):
        has_icon = False
        result_icons = self.css('#search-results-list li img')
        self.assertTrue(len(result_icons))
        for result_icon in result_icons:
            if result_icon.get_attribute('src').find(url_substring) > -1:
                has_icon = True
                break
        return has_icon

    def test_search_results_page_has_family_results(self):
        self.get('/search/?q=sapindaceae')
        self.assertTrue(self._has_icon('family'))

    def test_search_results_page_has_genus_results(self):
        self.get('/search/?q=sapindaceae')
        self.assertTrue(self._has_icon('genus'))

    def test_search_results_page_has_help_results(self):
        self.get('/search/?q=start')
        self.assertTrue(self._has_icon('help'))

    def test_search_results_page_has_glossary_results(self):
        self.get('/search/?q=abaxial')
        self.assertTrue(self._has_icon('glossary'))

    def test_search_results_page_returns_no_results(self):
        self.get('/search/?q=abcd')
        heading = self.css('h1')
        self.assertTrue(len(heading))
        self.assertEqual('No results for abcd', heading[0].text)
        message = self.css('#main p')
        self.assertTrue(len(message))
        self.assertEqual('Please adjust your search and try again.',
            message[0].text)

    def test_search_results_page_previously_failing_have_results(self):
        # Check a number of queries for which searches have failed in the
        # past, evidently due to out-of-date indexes. (To fix those, run
        # Haystack's update_index command with the --remove switch.)
        queries = ['physocarpus', 'ninebark', 'viburnum lantanoides',
            'nyssa', 'nyssa sylvatica', 'carex plantaginea',
            'cynoglossum virginianum']
        for query in queries:
            self.get('/search/?q=%s' % 'nyssa')
            result_links = self._result_links()
            self.assertTrue(len(result_links))

    def test_search_results_page_has_singular_heading(self):
        query = '%22simple+key+for+plant+identification%22'   # in quotes
        self.get('/search/?q=%s' % query)   # query that returns 1 result
        heading = self.css('h1')
        self.assertTrue(len(heading))
        self.assertTrue(heading[0].text.startswith('1 result for'))

    def test_search_results_page_heading_starts_with_page_number(self):
        self.get('/search/?q=monocot&page=2')
        heading = self.css('h1')
        self.assertTrue(len(heading))
        self.assertTrue(heading[0].text.startswith('Page 2: '))

    def test_search_results_page_previous_link_is_present(self):
        d = self.get('/search/?q=monocot&page=2')
        nav_links = self.css('.search-navigation a')
        self.assertEqual('← Previous', nav_links[0].text)

    def test_search_results_page_next_link_is_present(self):
        d = self.get('/search/?q=monocot&page=2')
        nav_links = self.css('.search-navigation a')
        self.assertEqual('Next →', nav_links[-1].text)

    def test_search_results_page_heading_number_has_thousands_comma(self):
        self.get('/search/?q=monocot')  # query that returns > 1,000 results
        heading = self.css('h1')
        self.assertTrue(len(heading))
        results_count = heading[0].text.split(' ')[0]
        self.assertTrue(results_count.find(',') > -1)
        self.assertTrue(int(results_count.replace(',', '')) > 1000)

    def test_search_results_page_omits_navigation_links_above_limit(self):
        MAX_PAGE_LINKS = 10
        self.get('/search/?q=monocot')  # query that returns > 1,000 results
        nav_links = self.css('.search-navigation li a')
        self.assertTrue(len(nav_links))
        # The number of links should equal the maximum page links: all
        # the page links minus one (the current unlinked page) plus one
        # for the Next link.
        self.assertTrue(len(nav_links) == MAX_PAGE_LINKS)

    def test_search_results_page_query_is_in_search_box(self):
        self.get('/search/?q=acer')
        search_box = self.css('#search input[type="text"]')
        self.assertTrue(len(search_box))
        self.assertTrue(search_box[0].get_attribute('value') == 'acer')

    def test_search_results_page_result_titles_are_not_excerpted(self):
        self.get('/search/?q=virginica')
        result_links = self._result_links()
        self.assertTrue(len(result_links))
        for link in result_links:
            self.assertTrue(link.text.find('...') == -1)

    def test_search_results_page_document_excerpts_ignore_marked_text(self):
        # Verify that search result document excerpts for species pages
        # no longer show text that is marked to be ignored, in this case
        # a series of repeating scientific names.
        self.get('/search/?q=rhexia+virginica')
        result_document_excerpts = self.css('#search-results-list li p')
        self.assertTrue(len(result_document_excerpts))
        species_page_excerpt = result_document_excerpts[0].text
        text_to_be_ignored = ('Rhexia virginica Rhexia virginica Rhexia '
            'virginica Rhexia virginica Rhexia virginica Rhexia virginica')
        self.assertEqual(species_page_excerpt.find(text_to_be_ignored), -1)

    def test_search_results_page_shows_some_text_to_left_of_excerpt(self):
        self.get('/search/?q=rhexia+virginica')
        result_document_excerpts = self.css('#search-results-list li p')
        self.assertTrue(len(result_document_excerpts))
        for excerpt in result_document_excerpts:
            # Rhexia should not appear right at the beginning after an
            # ellipsis, i.e., the excerpt should start with something
            # like '...Genus: Rhexia' rather than '...Rhexia'. This
            # means that our custom highlighter is adding some context
            # before the highlighted word as expected.
            if excerpt.text.startswith('...'):
                self.assertTrue(excerpt.text.find('...Rhexia') == -1)

    # Tests for search ranking.

    def test_search_results_page_scientific_name_returns_first_result(self):
        plants = [
            ('Acer rubrum', 'red maple'),
            ('Calycanthus floridus', 'eastern sweetshrub'),
            ('Halesia carolina', 'Carolina silverbell'),
            ('Magnolia virginiana', 'sweet-bay'),
            ('Vaccinium corymbosum', 'highbush blueberry')
        ]
        for scientific_name, common_names in plants:
            self.get('/search/?q=%s' % scientific_name.lower().replace(' ',
                                                                       '+'))
            result_links = self._result_links()
            self.assertTrue(len(result_links))
            self.assertEqual('%s (%s)' % (scientific_name, common_names),
                result_links[0].text)

    def test_search_results_page_common_name_returns_first_result(self):
        plants = [
            ('Ligustrum obtusifolium', 'border privet'),
            ('Matteuccia struthiopteris', 'fiddlehead fern, ostrich fern'),
            ('Nardus stricta', 'doormat grass'),
            ('Quercus bicolor', 'swamp white oak'),
            ('Rhus copallinum', 'winged sumac')
        ]
        for scientific_name, common_names in plants:
            common_name = common_names.split(',')[0]
            self.get('/search/?q=%s' % common_name.lower().replace(' ', '+'))
            result_links = self._result_links()
            self.assertTrue(len(result_links))
            self.assertEqual('%s (%s)' % (scientific_name, common_names),
                result_links[0].text)

    def test_search_results_page_family_returns_first_result(self):
        families = [
            'Azollaceae (mosquito fern family)',
            'Equisetaceae (horsetail family)',
            'Isoetaceae (quillwort family)',
            'Marsileaceae (pepperwort family)',
            'Salviniaceae (watermoss family)'
        ]
        for family in families:
            self.get('/search/?q=%s' % family.split(' ')[0].lower())
            result_links = self._result_links()
            self.assertTrue(len(result_links))
            self.assertEqual('Family: %s' % family, result_links[0].text)

    def test_search_results_page_genus_returns_first_result(self):
        genera = [
            'Claytonia (spring-beauty)',
            'Echinochloa (barnyard grass)',
            'Koeleria (Koeler\'s grass)',
            'Panicum (panicgrass)',
            'Saponaria (soapwort)',
            'Verbascum (mullein)'
        ]
        for genus in genera:
            self.get('/search/?q=%s' % genus.split(' ')[0].lower())
            result_links = self._result_links()
            self.assertTrue(len(result_links))
            self.assertEqual('Genus: %s' % genus, result_links[0].text)

    def test_search_results_page_glossary_term_returns_first_result(self):
        terms = ['acuminate', 'dichasial cyme', 'joint', 'perigynium',
            'terminal', 'woody']
        for term in terms:
            self.get('/search/?q=%s' % term.lower())
            result_links = self._result_links()
            self.assertTrue(len(result_links))
            self.assertEqual('Glossary: %s: %s' % (term[0].upper(), term),
                             result_links[0].text)

    # TODO: Add tests for plant groups and subgroups once they are
    # properly added (with any relevant friendly-title processing) to the
    # search indexes. (There is an upcoming user story for this.)

    # TODO: explore searching species names enclosed in quotes.
    # Maybe want to try and detect and search this way behind the
    # scenes if we can't reliably rank them first without quotes?

    # TODO: Test searching on synonyms.
    # Example:
    # q=saxifraga+pensylvanica
    # Returns:
    #Micranthes pensylvanica (swamp small-flowered-saxifrage)
    #Micranthes virginiensis (early small-flowered-saxifrage)

    #####
    # Tests to confirm that various searches return Simple Key pages:
    # - Group page (aka Level 1 page: the list of plant groups)
    # - Subgroup page (aka Level 2 page: a list of plant subgroups for
    #   a group)
    # - Results page (aka Level 3 page: the questions/results page for
    #   a plant subgroup)
    #####

    def _is_page_found(self, result_links, page_title_text):
        is_page_found = False
        for link in result_links:
            if link.text.find(page_title_text) > -1:
                is_page_found = True
                break
        return is_page_found

    def _is_group_page_found(self, result_links):
        return self._is_page_found(result_links,
                                   'Simple Key for Plant Identification')

    def _is_subgroup_page_found(self, result_links, group_name):
        return self._is_page_found(result_links,
                                   '%s: Simple Key' % group_name)

    def _is_results_page_found(self, result_links, group_name, subgroup_name):
        return self._is_page_found(
            result_links, '%s: %s: Simple Key' % (subgroup_name, group_name))

    # Search on the word key

    def test_search_results_has_simple_key_main_page(self):
        self.get('/search/?q=key')
        result_links = self._result_links()
        self.assertTrue(len(result_links))
        self.assertTrue(self._is_page_found(result_links,
            'Simple Key for Plant Identification'))

    # TODO: enable when Full Key is added to the search feature
    #def test_search_results_has_full_key_main_page(self):
    #    self.get('/search/?q=key')
    #    result_links = self._result_links()
    #    self.assertTrue(len(result_links))
    #    self.assertTrue(self._is_page_found(result_links,
    #        'Full Key for Plant Identification'))

    def test_search_results_has_dichotomous_key_main_page(self):
        self.get('/search/?q=key')
        result_links = self._result_links()
        self.assertTrue(len(result_links))
        self.assertTrue(self._is_page_found(result_links,
            'Dichotomous Key to Families'))

    # Search on site feature name "Simple Key"

    def test_search_results_have_simple_key_pages(self):
        self.get('/search/?q=simple%20key')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 2)
        results_with_simple_key_in_title = []
        for link in result_links:
            if link.text.find('Simple Key') > -1:
                results_with_simple_key_in_title.append(link)
        # There should be at least two pages with Simple Key in the
        # title: any of the initial groups list page, the subgroups list
        # pages, and the subgroup results pages.
        self.assertTrue(len(results_with_simple_key_in_title) > 1)

    # Search on main heading of plant group or subgroup pages

    def test_search_results_group_page_main_heading(self):
        self.get('/search/?q=which%20group')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_group_page_found(result_links))

    def test_search_results_subgroup_page_main_heading(self):
        self.get('/search/?q=these%20subgroups')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 5)
        self.assertTrue(self._is_subgroup_page_found(result_links,
                                                     'Woody Plants'))

    # Search on plant group or subgroup "friendly title"

    def test_search_results_have_group_page_for_friendly_title(self):
        self.get('/search/?q=woody%20plants')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_group_page_found(result_links))

    def test_search_results_have_subgroup_page_for_friendly_title(self):
        self.get('/search/?q=woody%20broad-leaved%20plants')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_subgroup_page_found(result_links,
                                                     'Woody Plants'))

    # Search on portion of plant group or subgroup "friendly name"

    def test_search_results_have_group_page_for_friendly_name(self):
        self.get('/search/?q=lianas')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_group_page_found(result_links))

    def test_search_results_have_subgroup_page_for_friendly_name(self):
        self.get('/search/?q=aroids')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_subgroup_page_found(
            result_links, 'Orchids and related plants'))

    # Search on portion of plant group or subgroup key characteristics
    # or exceptions text

    def test_search_results_have_group_page_for_key_characteristics(self):
        self.get('/search/?q=submersed')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_group_page_found(result_links))

    def test_search_results_have_subgroup_page_for_key_characteristics(self):
        self.get('/search/?q=%22sedges%20have%20edges%22')   # quoted query
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_subgroup_page_found(result_links,
                                                     'Grass-like plants'))

    def test_search_results_have_group_page_for_exceptions(self):
        self.get('/search/?q=amphibious')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_group_page_found(result_links))

    def test_search_results_have_subgroup_page_for_exceptions(self):
        self.get('/search/?q=curly%20stems')   # Horsetails
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_subgroup_page_found(result_links, 'Ferns'))

    # Search on plant scientific name

    def test_search_results_contain_results_page_for_scientific_name(self):
        self.get('/search/?q=dendrolycopodium%20dendroideum')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_results_page_found(
            result_links, 'Ferns',
            'Clubmosses and relatives, plus quillworts'))

    # Search on plant common name

    def test_search_results_contain_results_page_for_common_name(self):
        self.get('/search/?q=prickly%20tree-clubmoss')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_results_page_found(
            result_links, 'Ferns',
            'Clubmosses and relatives, plus quillworts'))

    # Search on plant genus name

    def test_search_results_contain_results_page_for_genus_name(self):
        self.get('/search/?q=dendrolycopodium')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_results_page_found(
            result_links, 'Ferns',
            'Clubmosses and relatives, plus quillworts'))

    # Search on lookalike name

    def test_lookalikes_are_in_search_indexes_for_many_pages(self):
        self.get('/search/?q=sometimes+confused+with')
        page_links = self.css('.search-navigation li')
        self.assertTrue(len(page_links) > 10)   # more than 100 results

    # Ensure that results for pages in the key have correct URLs
    # (TODO: more tests here)

    def test_orchid_subgroup_list_page_has_correct_url(self):   # Issue #788
        self.get('/search/?q=orchids%20and%20related%20plants')
        result_links = self.css('#search-results-list li a')
        # One of the results links should be for the Orchids Simple Key page.
        orchids_link = None
        for result_link in result_links:
            if result_link.text.find('Orchids') > -1:
                orchids_link = result_link
                break
        self.assertTrue(
            orchids_link.text == 'Orchids and related plants: Simple Key')
        orchids_link_url = orchids_link.get_attribute('href')
        self.assertTrue(orchids_link_url.endswith('/simple/monocots/'))

    #####
    # Dichotomous Key search results tests
    #####

    def test_search_results_contain_dichotomous_key_main_page(self):
        self.get('/search/?q=dichotomous%20key')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(
            result_links, 'Dichotomous Key to Families'))

    def test_search_results_contain_dichotomous_key_group_pages(self):
        self.get('/search/?q=group%201')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links,
                                            'Group 1: Dichotomous Key'))

    def test_search_results_contain_dichotomous_key_family_pages(self):
        self.get('/search/?q=cornaceae')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(
            result_links, 'Cornaceae: Dichotomous Key'))

    def test_search_results_contain_dichotomous_key_genus_pages(self):
        self.get('/search/?q=pseudolycopodiella')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(
            result_links, 'Pseudolycopodiella: Dichotomous Key'))

    def test_search_results_contain_dichotomous_key_breadcrumbs(self):
        self.get('/search/?q=liliaceae%20dichotomous')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertEqual(result_links[0].text, 'Liliaceae: Dichotomous Key')
        result_excerpts = self.css('#search-results-list li p')
        self.assertTrue(result_excerpts[0].text.find(
            'You are here: Dichotomous Key > Liliaceae') > -1);

    def test_search_results_contain_dichotomous_key_page_text(self):
        self.get('/search/?q=cystopteris%20difficult%20stunted')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertEqual(result_links[0].text, 'Cystopteris: Dichotomous Key')
        result_excerpts = self.css('#search-results-list li p')
        self.assertTrue(result_excerpts[0].text.find(
            'Cystopteris is a difficult genus due to hybridization') > -1);

    def test_search_results_contain_dichotomous_key_leads_text(self):
        self.get('/search/?q=rachises%20costae%20indusia')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertEqual(result_links[0].text, 'Cystopteris: Dichotomous Key')
        result_excerpts = self.css('#search-results-list li p')
        self.assertTrue(result_excerpts[0].text.find(
            '1b. Rachises, costae, and') > -1);

    def test_search_results_contain_dichotomous_key_single_lead_text(self):
        self.get('/search/?q=genus%20exactly%20one%20species')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        result_excerpts = self.css('#search-results-list li p')
        self.assertTrue(result_excerpts[0].text.find(
            'This genus contains exactly one species.') > -1);

    def test_search_results_contain_species_page_info_from_flora(self):
        self.get('/search/?q=understories%20cool%20woods')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        result_excerpts = self.css('#search-results-list li p')
        expected_excerpt_text = '...the understories of cool woods.'
        self.assertTrue(
            result_excerpts[0].text.find(expected_excerpt_text) > -1 or
            result_excerpts[1].text.find(expected_excerpt_text) > -1);

    # Test searching miscellaneous pages around the site (about, etc.)

    def test_search_results_contain_about_page(self):
        self.get('/search/?q=national%20science%20foundation')
        result_links = self._result_links()
        self.assertTrue(len(result_links))
        self.assertTrue(self._is_page_found(result_links, 'About Go Botany'))

    def test_search_results_contain_getting_started_page(self):
        self.get('/search/?q=get%20started')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links,
            'Getting Started with the Simple Key'))

    def test_search_results_contain_advanced_map_page(self):
        self.get('/search/?q=advanced%20map')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links,
            'Advanced Map to Groups'))

    def test_search_results_contain_video_help_topics_page(self):
        self.get('/search/?q=video%20help')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links,
            'Video Help Topics'))

    def test_search_results_contain_dichotomous_key_help_page(self):
        self.get('/search/?q=dichotomous%20key%20help')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links,
            "What's a Dichotomous Key?"))

    def test_search_results_contain_privacy_policy_page(self):
        self.get('/search/?q=privacy')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links, 'Privacy Policy'))

    def test_search_results_contain_terms_of_use_page(self):
        self.get('/search/?q=terms')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links, 'Terms of Use'))

    def test_search_results_contain_teaching_page(self):
        self.get('/search/?q=teaching')
        result_links = self._result_links()
        self.assertTrue(len(result_links) > 0)
        self.assertTrue(self._is_page_found(result_links, 'Teaching'))

    # Search on terms containing various special characters.

    def test_search_results_found_hyphenated_words(self):
        self.get('/search/?q=meadow-rue')
        self.assertTrue(len(self._result_links()) > 0)

    def test_search_results_found_hyphenated_words_first_possessive(self):
        self.get('/search/?q=wild+goat%27s-rue')
        self.assertTrue(len(self._result_links()) > 0)


class PlantOfTheDayFunctionalTests(FunctionalTestCase):

    def test_home_page_has_plant_of_the_day(self):
        self.get('/')
        potd_heading = self.css1('#potd .details h2')
        self.assertTrue(potd_heading.text.startswith('Plant of the day'))

    def test_plant_of_the_day_has_linked_image(self):
        self.get('/')
        self.css('#potd a img')

    def test_plant_of_the_day_has_description_excerpt(self):
        self.get('/')
        self.css('#potd .details p')

    def test_plant_of_the_day_has_learn_more_button(self):
        self.get('/')
        self.css('#potd .details a.learn-more')

    def test_plant_of_the_day_feed_exists(self):
        self.get('/plantoftheday/')
        feed1 = self.driver.page_source
        self.get('/plantoftheday/atom.xml')
        feed2 = self.driver.page_source
        self.assertEqual(feed1, feed2)


class SimpleKeyFunctionalTests(FunctionalTestCase):

    def test_simple_first_level_page_title(self):
        self.get('/simple/')
        title = self.driver.title
        self.assertEqual(title,
            'Simple Key for Plant Identification: Go Botany')

    def test_simple_first_level_page_main_heading(self):
        self.get('/simple/')
        heading = self.css1('h1').text
        self.assertEqual(heading,
            'Simple Key: Which group best describes your plant?')

    def test_groups_page(self):
        self.get('/simple/')

        h = self.css('h2')
        self.assertEqual(len(h), 7)   # seven h2 headings, including Help
        assert h[0].text.startswith('Woody plants')
        assert h[1].text.startswith('Aquatic plants')
        assert h[2].text.startswith('Grass-like plants')
        assert h[3].text.startswith('Orchids and related plants')
        assert h[4].text.startswith('Ferns')
        assert h[5].text.startswith('All other flowering non-woody plants')

        # Do group links get constructed correctly?

        e = self.css1('#main .action-link')
        self.assertEqual('WOODY PLANTS', e.text)   # uppercased by CSS
        self.assertTrue(e.get_attribute('href').endswith(
            '/simple/woody-plants/'))

    def test_subgroups_page(self):
        self.get('/simple/ferns/')
        h = self.css('h2')
        self.assertEqual(len(h), 4)   # four h2 headings, including Help
        assert h[0].text.startswith('True ferns and moonworts')
        assert h[1].text.startswith('Clubmosses and relatives, plus quillworts')
        assert h[2].text.startswith('Horsetails and scouring-rushes')
        e = self.css('#main .action-link')
        self.assertTrue(
            e[0].get_attribute('href').endswith('/ferns/monilophytes/'))
        self.assertTrue(
            e[1].get_attribute('href').endswith('/ferns/lycophytes/'))
        self.assertTrue(
            e[2].get_attribute('href').endswith('/ferns/equisetaceae/'))


class FullKeyFunctionalTests(FunctionalTestCase):

    def test_full_first_level_page_title(self):
        self.get('/full/')
        title = self.driver.title
        self.assertEqual(title,
            'Full Key for Plant Identification: Go Botany')

    def test_full_first_level_page_main_heading(self):
        self.get('/full/')
        heading = self.css1('h1').text
        self.assertEqual(heading,
            'Full Key: Which group best describes your plant?')


class FamilyPageFunctionalTests(FunctionalTestCase):

    def test_family_page(self):
        self.get('/family/lycopodiaceae/')
        heading = self.css('#main h1')
        self.assertTrue(len(heading))
        self.assertTrue(
            heading[0].text == 'Family: Lycopodiaceae — club moss family')

    def test_family_page_has_example_images(self):
        response = self.get('/family/lycopodiaceae/')
        example_images = self.css('#main .pics a img')
        self.assertTrue(len(example_images))

    def test_family_page_has_list_of_genera(self):
        self.get('/family/lycopodiaceae/')
        genera = self.css('#main .genera li')
        self.assertTrue(len(genera))


class GenusPageFunctionalTests(FunctionalTestCase):

    def test_genus_page(self):
        self.get('/genus/dendrolycopodium/')
        heading = self.css('#main h1')
        self.assertTrue(len(heading))
        self.assertTrue(
            heading[0].text == 'Genus: Dendrolycopodium — tree-clubmoss')

    def test_genus_page_has_example_images(self):
        self.get('/genus/dendrolycopodium/')
        example_images = self.css('#main .pics a img')
        self.assertTrue(len(example_images))

    def test_genus_page_has_family_link(self):
        self.get('/genus/dendrolycopodium/')
        family_link = self.css('#main p.family a')
        self.assertTrue(len(family_link))

    def test_genus_page_has_list_of_species(self):
        self.get('/genus/dendrolycopodium/')
        species = self.css('#main .species li')
        self.assertTrue(len(species))


class SpeciesPageFunctionalTests(FunctionalTestCase):

    def crumb(self, n):
        return self.css('#breadcrumb a')[n].text

    def test_simple_key_species_page_has_breadcrumb(self):
        self.get('/species/adiantum/pedatum/')
        self.assertTrue(self.css1('#breadcrumb'))

    # Test breadcrumb trails for a species included in the Simple Key, and
    # a species not included in the Simple Key. These should have
    # breadcrumbs for the Simple and Full Keys, respectively.

    def test_simplekey_species_breadcrumbs(self):
        self.get('/species/dendrolycopodium/dendroideum/?pile=lycophytes')
        self.assertEqual(self.crumb(0), 'Simple Key')
        self.assertEqual(self.crumb(1), 'Ferns')
        self.assertEqual(self.crumb(2),
            'Clubmosses and relatives, plus quillworts')

    def test_fullkey_species_breadcrumbs(self):
        self.get('/species/diphasiastrum/complanatum/?pile=lycophytes')
        self.assertEqual(self.crumb(0), 'Full Key')
        self.assertEqual(self.crumb(1), 'Ferns')
        self.assertEqual(self.crumb(2),
            'Clubmosses and relatives, plus quillworts')

    # Test breadcrumb trails for the same species, but coming from the
    # Dichotomous Key. Both should have Dichotomous Key breadcrumbs.

    def test_simplekey_species_dichotomous_breadcrumbs(self):
        self.get('/species/dendrolycopodium/dendroideum/?key=dichotomous')
        self.assertEqual(self.crumb(0), 'Dichotomous Key')
        self.assertEqual(self.crumb(1), 'Lycopodiaceae')
        self.assertEqual(self.crumb(2), 'Dendrolycopodium')

    def test_fullkey_species_dichotomous_breadcrumbs(self):
        self.get('/species/diphasiastrum/complanatum/?key=dichotomous')
        self.assertEqual(self.crumb(0), 'Dichotomous Key')
        self.assertEqual(self.crumb(1), 'Lycopodiaceae')
        self.assertEqual(self.crumb(2), 'Diphasiastrum')

    # Test photo titles and credits.

    def _photos_have_expected_caption_format(self, species_page_url):
        # For a species page, make sure the plant photos have the expected
        # format for title/alt text that gets formatted on the fly atop
        # each photo when it is viewed large. The text should contain a
        # title, image type, contributor, copyright holder. It can also
        # optionally have a "source" note at the end.
        REGEX_PATTERN = '.*: .*\. ~ By .*\. ~ Copyright .*\s+.( ~ .\s+)?'
        self.get(species_page_url)
        links = self.css('#species-images a')
        self.assertTrue(len(links))
        for link in links:
            title = link.get_attribute('title')
            self.assertTrue(re.match(REGEX_PATTERN, title))
        images = self.css('#species-images a img')
        self.assertTrue(len(images))
        for image in images:
            alt_text = image.get_attribute('alt')
            self.assertTrue(re.match(REGEX_PATTERN, alt_text))

    def test_species_page_photos_have_title_credit_copyright(self):
        species_page_url = '/species/dendrolycopodium/dendroideum/'
        self._photos_have_expected_caption_format(species_page_url)

    def test_species_page_photos_have_title_credit_copyright_source(self):
        # Some images on this page have "sources" specified for them.
        species_page_url = ('/species/gymnocarpium/dryopteris/')
        self._photos_have_expected_caption_format(species_page_url)


class LookalikesFunctionalTests(FunctionalTestCase):

    def test_species_pages_have_lookalikes(self):
        # Verify a sampling of the species expected to have lookalikes.
        SPECIES = ['Huperzia appressa', 'Lonicera dioica', 'Actaea rubra',
            'Digitalis purpurea', 'Brachyelytrum aristosum']
        for s in SPECIES:
            url = '/species/%s/' % s.replace(' ', '/').lower()
            self.get(url)
            heading = self.css('.additional-info .lookalikes h2')
            self.assertTrue(heading)
            lookalikes = self.css('.additional-info .lookalikes dt')
            self.assertTrue(len(lookalikes) > 0)
            for lookalike in lookalikes:
                self.assertTrue(len(lookalike.text) > 0)
            notes = self.css('.additional-info .lookalikes dd')
            self.assertTrue(len(notes) > 0)
            for note in notes:
                self.assertTrue(len(note.text) > 0)

    def test_lookalikes_with_notes(self):
        self.get('/species/abies/balsamea/')
        lookalike = self.css('.additional-info .lookalikes dt')[0].text
        notes = self.css('.additional-info .lookalikes dd')[0].text
        self.assertTrue(lookalike.find(':') > -1);
        self.assertTrue(len(notes) > 0)
        self.assertTrue(notes.find('winter buds not resinous,') > -1)

    def test_lookalikes_without_notes(self):
        self.get('/species/abies/concolor/')
        lookalike = self.css('.additional-info .lookalikes dt')[0].text
        notes = self.css('.additional-info .lookalikes dd')
        self.assertTrue(lookalike.find(':') == -1);
        self.assertTrue(len(notes) == 0)


class HomeFunctionalTests(FunctionalTestCase):

    def test_home_page(self):
        self.get('/')

        title = self.driver.title
        self.assertEqual(title, 'Go Botany: Native Plant Trust')

        get_started = self.css1('#cta')
        page_url = get_started.get_attribute('href')
        self.assertTrue(page_url.endswith('/simple/'))
        self.assertEqual(get_started.text, 'SIMPLE KEY') # styled uppercase

    def test_copyright_contains_current_year(self):
        self.get('/')
        copyright = self.css1('.footer__copyright')
        current_year = str(datetime.now().year)
        self.assertIn(current_year, copyright.text)


class NavigationFunctionalTests(FunctionalTestCase):

    def _get_anchor(self, on_page='', anchor_label='', within=''):
        self.get(on_page)
        e = self.css1(within)
        a = self.link_saying(anchor_label, e)
        return a

    # Header navigation items: linked, unlinked

    def test_header_home_item_is_linked(self):
        self.get('/help/')   # should be linked on any page except home
        item = self.css1('nav li.home a')
        self.assertTrue(item.get_attribute('href'))

    def test_header_home_item_is_unlinked(self):
        self.get('/')   # should not be linked on home page
        item = self.css1('nav li.home a')
        self.assertFalse(item.get_attribute('href'))

    def test_header_simple_key_item_is_linked(self):
        self.get('/help/')
        item = self.css1('nav li.simple a')
        self.assertTrue(item.get_attribute('href'))

    def test_header_simple_key_item_is_unlinked(self):
        self.get('/simple/')
        item = self.css1('nav li.simple a')
        self.assertFalse(item.get_attribute('href'))

    def test_header_plantshare_item_is_linked(self):
        self.get('/help/')
        item = self.css1('nav li.plantshare a')
        self.assertTrue(item.get_attribute('href'))

    def test_header_plantshare_item_is_unlinked(self):
        self.get(f'/{SHARE_SECTION_SLUG}/')
        item = self.css1('nav li.plantshare a')
        self.assertFalse(item.get_attribute('href'))

    def test_header_full_key_item_is_linked(self):
        self.get('/help/')
        item = self.css1('nav li.full a')
        self.assertTrue(item.get_attribute('href'))

    def test_header_full_key_item_is_unlinked(self):
        self.get('/full/')
        item = self.css1('nav li.full a')
        self.assertFalse(item.get_attribute('href'))

    def test_header_dichotomous_key_item_is_linked(self):
        self.get('/help/')
        item = self.css1('nav li.dkey a')
        self.assertTrue(item.get_attribute('href'))

    def test_header_dichotomous_key_item_is_unlinked(self):
        self.get('/dkey/')
        item = self.css1('nav li.dkey a')
        self.assertFalse(item.get_attribute('href'))

    def test_header_teaching_item_is_linked(self):
        self.get('/help/')
        item = self.css1('nav li.teaching a')
        self.assertTrue(item.get_attribute('href'))

    def test_header_teaching_item_is_unlinked(self):
        self.get('/teaching/')
        item = self.css1('nav li.teaching a')
        self.assertFalse(item.get_attribute('href'))

    def test_header_help_item_is_linked(self):
        self.get('/')
        item = self.css1('nav li.help a')
        self.assertTrue(item.get_attribute('href'))

    def test_header_help_item_is_unlinked(self):
        self.get('/help/')
        item = self.css1('nav li.help a')
        self.assertFalse(item.get_attribute('href'))

    # Main headings of top pages in each section and a few within
    # (Style: these should match their navigation item labels closely.)

    def test_main_heading_simple_key(self):
        self.get('/simple/')
        self.assertEqual(self.css1('h1').text,
            'Simple Key: Which group best describes your plant?')

    def test_main_heading_simple_key_subgroups_list(self):
        self.get('/simple/woody-plants/')
        self.assertEqual(self.css1('h1').text,
            'Woody plants: Is your plant in one of these subgroups?')

    def test_main_heading_plantshare(self):
        self.get(f'/{SHARE_SECTION_SLUG}/')
        self.assertEqual(self.css1('h1').text, f'{SHARE_SECTION_FULL_NAME}')

    def test_main_heading_full_key(self):
        self.get('/full/')
        self.assertEqual(self.css1('h1').text,
            'Full Key: Which group best describes your plant?')

    def test_main_heading_full_key_subgroups_list(self):
        self.get('/full/ferns/')
        self.assertEqual(self.css1('h1').text,
            'Ferns: Is your plant in one of these subgroups?')

    def test_main_heading_dichotomous_key(self):
        self.get('/dkey/')
        self.assertEqual(self.css1('h1').text, 'Dichotomous Key to Families')

    def test_main_heading_teaching(self):
        self.get('/teaching/')
        self.assertEqual(self.css1('h1').text, 'Teaching')

    def test_main_heading_help(self):
        self.get('/help/')
        self.assertEqual(self.css1('h1').text, 'Help')

    # Footer navigation items: linked, unlinked

    def test_footer_home_item_is_linked(self):
        self.get('/help/')   # should be linked on any page except home
        item = self.css1('footer li.home a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_home_item_is_unlinked(self):
        self.get('/')   # should not be linked on home page
        item = self.css1('footer li.home a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_simple_key_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.simple a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_simple_key_item_is_unlinked(self):
        self.get('/simple/')
        item = self.css1('footer li.simple a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_plantshare_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.plantshare a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_plantshare_item_is_unlinked(self):
        self.get(f'/{SHARE_SECTION_SLUG}/')
        item = self.css1('footer li.plantshare a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_full_key_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.full a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_full_key_item_is_unlinked(self):
        self.get('/full/')
        item = self.css1('footer li.full a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_dichotomous_key_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.dkey a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_dichotomous_key_item_is_unlinked(self):
        self.get('/dkey/')
        item = self.css1('footer li.dkey a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_teaching_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.teaching a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_teaching_item_is_unlinked(self):
        self.get('/teaching/')
        item = self.css1('footer li.teaching a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_help_item_is_linked(self):
        self.get('/')
        item = self.css1('footer li.help a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_help_item_is_unlinked(self):
        self.get('/help/')
        item = self.css1('footer li.help a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_privacy_policy_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.privacy a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_privacy_policy_item_is_unlinked(self):
        self.get('/privacy/')
        item = self.css1('footer li.privacy a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_terms_of_use_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.terms a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_terms_of_use_item_is_unlinked(self):
        self.get('/terms-of-use/')
        item = self.css1('footer li.terms a')
        self.assertFalse(item.get_attribute('href'))

    def test_footer_contact_item_is_linked(self):
        self.get('/help/')
        item = self.css1('footer li.contact a')
        self.assertTrue(item.get_attribute('href'))

    def test_footer_contact_item_is_unlinked(self):
        self.get('/contact/')
        item = self.css1('footer li.contact a')
        self.assertFalse(item.get_attribute('href'))


class GlossaryFunctionalTests(FunctionalTestCase):

    def test_getting_started_has_link_to_glossary(self):
        self.get('/start/')
        link = self.css1('nav li.glossary a')
        self.assertEqual('Glossary', link.text)
        self.assertTrue(link.get_attribute('href').endswith('/glossary/a/'))

    def test_glossary_a_page_contains_a_terms(self):
        self.get('/glossary/a/')
        xterms = self.css('#terms dt')
        first_term = xterms[0].text
        last_term = xterms[-1].text
        self.assertTrue(first_term.startswith('a'))
        self.assertTrue(last_term.startswith('a'))

    def test_glossary_g_page_contains_g_terms(self):
        self.get('/glossary/g/')
        xterms = self.css('#terms dt')
        first_term = xterms[0].text
        last_term = xterms[-1].text
        self.assertTrue(first_term.startswith('g'))
        self.assertTrue(last_term.startswith('g'))

    def test_glossary_z_page_contains_z_terms(self):
        self.get('/glossary/z/')
        xterms = self.css('#terms dt')
        first_term = xterms[0].text
        last_term = xterms[-1].text
        self.assertTrue(first_term.startswith('z'))
        self.assertTrue(last_term.startswith('z'))

    def test_glossary_g_page_does_not_link_to_itself(self):
         self.get('/glossary/g/')
         g_anchor = self.css('#alphabet li:nth-child(7) a')[0]
         self.assertFalse(g_anchor.get_attribute('href'))

    def test_glossary_g_page_link_to_other_letters(self):
        self.get('/glossary/g/')
        a_link = self.css('#alphabet li:nth-child(1) a')[0]
        self.assertEqual('A', a_link.text)
        b_link = self.css('#alphabet li:nth-child(2) a')[0]
        self.assertEqual('B', b_link.text)
        c_link = self.css('#alphabet li:nth-child(3) a')[0]
        self.assertEqual('C', c_link.text)

    def test_glossary_g_page_link_is_correct(self):
        self.get('/glossary/a/')
        letter_links = self.css('#alphabet li')
        g_link = self.css('#alphabet li:nth-child(7) a')[0]
        self.assertTrue(g_link.get_attribute('href').endswith('/glossary/g/'))


class TeachingFunctionalTests(FunctionalTestCase):
    TEACHING_URL_PATH = '/teaching/'

    def _h2_headings(self):
        return [heading.text for heading in self.css('h2')]

    def _sidebar_headings(self):
        return [heading.text for heading in self.css('#sidebar h4')]

    def test_teaching_page_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            self.TEACHING_URL_PATH)
        self.assertEqual(200, response.status_code)

    def test_teaching_page_title(self):
        teaching_page = self.get(self.TEACHING_URL_PATH)
        self.assertEqual('Teaching: Go Botany', teaching_page.title)

    def test_teaching_page_main_heading(self):
        self.get(self.TEACHING_URL_PATH)
        heading = self.css1('h1').text
        self.assertEqual('Teaching', heading)

    def test_teaching_page_has_share_section(self):
        self.get(self.TEACHING_URL_PATH)
        self.assertTrue('Share your ideas' in self._h2_headings())

    def test_teaching_page_has_teaching_tools_section(self):
        self.get(self.TEACHING_URL_PATH)
        self.assertTrue('Teaching tools' in self._h2_headings())


class HelpFunctionalTests(FunctionalTestCase):

    PATHS = {
        'HELP': '/help/',
        'START': '/start/',
        'VIDEO': '/video/',
        'MAP': '/map/',
        'GLOSSARY': '/glossary/',
        'ABOUT': '/about/',
        'CONTRIBUTORS': '/contributors/'
    }

    # Help page

    def test_help_page_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            self.PATHS['HELP'])
        self.assertEqual(200, response.status_code)

    def test_help_page_title(self):
        help_page = self.get(self.PATHS['HELP'])
        self.assertEqual(help_page.title, 'Help: Go Botany')

    def test_help_page_main_heading(self):
        self.get(self.PATHS['HELP'])
        self.assertEqual(self.css1('h1').text, 'Help')

    # Getting Started with the Simple Key page

    def test_getting_started_simple_key_page_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            self.PATHS['START'])
        self.assertEqual(200, response.status_code)

    def test_getting_started_simple_key_page_title(self):
        getting_started_page = self.get(self.PATHS['START'])
        self.assertEqual(getting_started_page.title,
            'Getting Started: Simple Key: Help: Go Botany')

    def test_getting_started_simple_key_page_main_heading(self):
        self.get(self.PATHS['START'])
        self.assertEqual(self.css1('h1').text, 'Getting Started: Simple Key')

    # Video Help Topics page

    def test_video_help_topics_page_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            self.PATHS['VIDEO'])
        self.assertEqual(200, response.status_code)

    def test_video_help_topics_page_title(self):
        video_help_topics_page = self.get(self.PATHS['VIDEO'])
        self.assertEqual(video_help_topics_page.title,
            'Video Help Topics: Help: Go Botany')

    def test_video_help_topics_page_main_heading(self):
        self.get(self.PATHS['VIDEO'])
        self.assertEqual(self.css1('h1').text, 'Video Help Topics')

    # Advanced Map to Groups page

    def test_advanced_map_to_groups_page_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            self.PATHS['MAP'])
        self.assertEqual(200, response.status_code)

    def test_advanced_map_to_groups_page_title(self):
        advanced_map_page = self.get(self.PATHS['MAP'])
        self.assertEqual(advanced_map_page.title,
            'Map to Plant Groups: Help: Go Botany')

    def test_advanced_map_to_groups_page_main_heading(self):
        self.get(self.PATHS['MAP'])
        self.assertEqual(self.css1('h1').text, 'Map to Plant Groups')

    # Glossary first ("A") page. More glossary tests in GlossaryTests class

    def test_glossary_redirects_to_first_page(self):
        response = requests.get('http://localhost:8000' + \
            self.PATHS['GLOSSARY'])
        self.assertTrue(response.url.endswith(self.PATHS['GLOSSARY'] + 'a/'))

    def test_glossary_first_page_title(self):
        glossary_page = self.get(self.PATHS['GLOSSARY'])
        self.assertEqual(glossary_page.title,
            'Glossary: A: Help: Go Botany')

    def test_glossary_first_page_main_heading(self):
        self.get(self.PATHS['GLOSSARY'])
        self.assertEqual(self.css1('h1').text, 'Glossary: A')

    # About Go Botany page

    def test_about_go_botany_page_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            self.PATHS['ABOUT'])
        self.assertEqual(200, response.status_code)

    def test_about_go_botany_page_title(self):
        about_page = self.get(self.PATHS['ABOUT'])
        self.assertEqual(about_page.title,
            'About Go Botany: Help: Go Botany')

    def test_about_go_botany_page_main_heading(self):
        self.get(self.PATHS['ABOUT'])
        self.assertEqual(self.css1('h1').text, 'About Go Botany')

    # Contributors page

    def test_contributors_page_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            self.PATHS['CONTRIBUTORS'])
        self.assertEqual(200, response.status_code)

    def test_contributors_page_title(self):
        contributors_page = self.get(self.PATHS['CONTRIBUTORS'])
        self.assertEqual(contributors_page.title,
            'Contributors: Help: Go Botany')

    def test_about_go_botany_page_main_heading(self):
        self.get(self.PATHS['CONTRIBUTORS'])
        self.assertEqual(self.css1('h1').text, 'Contributors')


class SitemapFunctionalTests(FunctionalTestCase):

    def test_sitemap_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            '/sitemap.txt')
        self.assertEqual(200, response.status_code)


class SpeciesListFunctionalTests(FunctionalTestCase):

    def test_species_list_returns_ok(self):
        response = requests.get('http://localhost:8000' + \
            '/list/')
        self.assertEqual(200, response.status_code)


class PlantShareFunctionalTests(FunctionalTestCase):

    def test_main_plantshare_page_appears(self):
        page = self.get(f'/{SHARE_SECTION_SLUG}/')
        heading = self.css1('h1').text
        self.assertEqual(f'{SHARE_SECTION_FULL_NAME}', heading)

    def test_forgot_password_page_appears(self):
        page = self.get(f'/{SHARE_SECTION_SLUG}/accounts/password/reset/')
        heading = self.css1('h1').text
        self.assertEqual('Forgot Password', heading)