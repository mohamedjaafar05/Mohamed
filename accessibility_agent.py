import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urlparse
from collections import Counter
import colorsys

class AccessibilityAgent:
    def __init__(self, url):
        self.url = url
        self.issues = []
        self.warnings = []
        self.passed_checks = []
    
    def fetch_page(self):
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(self.url, headers=headers, timeout=10)
            if response.status_code == 200:
                return response.text
            else:
                raise Exception(f"Failed to fetch page. Status code: {response.status_code}")
        except Exception as e:
            raise Exception(f"Error fetching page: {e}")
    
    def check_alt_texts(self, soup):
        """Check for missing or inadequate alt text on images"""
        images = soup.find_all("img")
        missing_alt = 0
        decorative_images = 0
        
        for i, img in enumerate(images, 1):
            src = img.get('src', 'unknown')
            # Get location info
            location = self._get_element_location(img)
            
            if not img.has_attr("alt"):
                fix_suggestion = f"Add alt=\"descriptive text\" to the <img> tag"
                self.issues.append({
                    'type': 'missing_alt',
                    'message': f"Image #{i} missing alt attribute",
                    'location': location,
                    'element': f"<img src=\"{src[:50]}...\"",
                    'fix': fix_suggestion
                })
                missing_alt += 1
            elif img['alt'].strip() == "":
                # Empty alt is okay for decorative images
                decorative_images += 1
            elif len(img['alt'].strip()) < 3:
                fix_suggestion = f"Expand alt text to be more descriptive of the image content"
                self.warnings.append({
                    'type': 'short_alt',
                    'message': f"Image #{i} has very short alt text: '{img['alt']}'",
                    'location': location,
                    'element': f"<img src=\"{src[:50]}...\" alt=\"{img['alt']}\">",
                    'fix': fix_suggestion
                })
        
        if missing_alt == 0 and len(images) > 0:
            self.passed_checks.append(f"All {len(images)} images have alt attributes")
    
    def check_form_labels(self, soup):
        """Enhanced form label checking"""
        inputs = soup.find_all(["input", "textarea", "select"])
        unlabeled_inputs = 0
        
        for i, inp in enumerate(inputs, 1):
            input_type = inp.get('type', 'text')
            
            # Skip buttons and hidden inputs
            if input_type in ['button', 'submit', 'reset', 'hidden']:
                continue
            
            has_label = False
            input_id = inp.get('id')
            location = self._get_element_location(inp)
            
            # Check for explicit label
            if input_id:
                label = soup.find("label", attrs={"for": input_id})
                if label:
                    has_label = True
            
            # Check for implicit label (input wrapped in label)
            if not has_label:
                parent_label = inp.find_parent("label")
                if parent_label:
                    has_label = True
            
            # Check for aria-label or aria-labelledby
            if not has_label:
                if inp.get('aria-label') or inp.get('aria-labelledby'):
                    has_label = True
            
            if not has_label:
                # Provide specific fix suggestions
                if input_id:
                    fix_suggestion = f"Add <label for=\"{input_id}\">Label text</label> before this input"
                else:
                    fix_suggestion = f"Add an id to the input and create <label for=\"input-id\">Label text</label>, or wrap input in <label>Label text <input...></label>"
                
                self.issues.append({
                    'type': 'missing_label',
                    'message': f"Form {input_type} input #{i} missing proper label",
                    'location': location,
                    'element': f"<{inp.name} type=\"{input_type}\"" + (f" id=\"{input_id}\"" if input_id else "") + ">",
                    'fix': fix_suggestion
                })
                unlabeled_inputs += 1
        
        total_inputs = len([inp for inp in inputs if inp.get('type', 'text') not in ['button', 'submit', 'reset', 'hidden']])
        if unlabeled_inputs == 0 and total_inputs > 0:
            self.passed_checks.append(f"All {total_inputs} form inputs have proper labels")
    
    def check_headings(self, soup):
        """Check heading structure and hierarchy"""
        headings = soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
        
        if not headings:
            self.issues.append({
                'type': 'no_headings',
                'message': "No heading elements found on page",
                'location': "Document",
                'element': "<body>",
                'fix': "Add heading elements (h1, h2, h3, etc.) to structure your content hierarchically"
            })
            return
        
        h1_headings = soup.find_all('h1')
        h1_count = len(h1_headings)
        
        if h1_count == 0:
            self.issues.append({
                'type': 'no_h1',
                'message': "No H1 heading found",
                'location': "Document",
                'element': "<body>",
                'fix': "Add an <h1> element as the main page title, typically near the top of the page"
            })
        elif h1_count > 1:
            locations = [self._get_element_location(h1) for h1 in h1_headings]
            self.warnings.append({
                'type': 'multiple_h1',
                'message': f"Multiple H1 headings found ({h1_count})",
                'location': f"Found at: {', '.join(locations)}",
                'element': f"{h1_count} <h1> elements",
                'fix': "Use only one <h1> per page for the main title, convert others to <h2> or appropriate level"
            })
        
        # Check for heading level skipping
        levels = []
        heading_info = []
        for heading in headings:
            level = int(heading.name[1])
            levels.append(level)
            heading_info.append((level, heading, self._get_element_location(heading)))
        
        for i in range(1, len(levels)):
            if levels[i] - levels[i-1] > 1:
                current_heading = heading_info[i]
                self.warnings.append({
                    'type': 'heading_skip',
                    'message': f"Heading level skipped: {heading_info[i-1][0]} to {current_heading[0]}",
                    'location': current_heading[2],
                    'element': f"<h{current_heading[0]}>{current_heading[1].get_text()[:30]}...</h{current_heading[0]}>",
                    'fix': f"Change to <h{levels[i-1] + 1}> or add intermediate heading levels"
                })
                break
        
        if h1_count == 1 and len(headings) > 1:
            self.passed_checks.append("Proper heading hierarchy detected")
    
    def check_links(self, soup):
        """Check link accessibility"""
        links = soup.find_all('a', href=True)
        issues_found = 0
        
        for i, link in enumerate(links, 1):
            link_text = link.get_text(strip=True)
            href = link.get('href', '')
            location = self._get_element_location(link)
            
            # Check for empty link text
            if not link_text:
                # Check if there's an image with alt text inside
                img = link.find('img')
                if not img or not img.get('alt'):
                    self.issues.append({
                        'type': 'empty_link',
                        'message': f"Link #{i} has no accessible text",
                        'location': location,
                        'element': f"<a href=\"{href[:30]}...\">",
                        'fix': "Add descriptive text inside the link or alt text to images within the link"
                    })
                    issues_found += 1
            
            # Check for generic link text
            elif link_text.lower() in ['click here', 'read more', 'more', 'link']:
                self.warnings.append({
                    'type': 'generic_link',
                    'message': f"Link #{i} has generic text: '{link_text}'",
                    'location': location,
                    'element': f"<a href=\"{href[:30]}...\">{link_text}</a>",
                    'fix': "Replace with descriptive text that explains where the link goes or what it does"
                })
            
            # Check for links that open in new window without warning
            if link.get('target') == '_blank':
                if 'new window' not in link_text.lower() and 'new tab' not in link_text.lower():
                    aria_label = link.get('aria-label', '')
                    if 'new window' not in aria_label.lower():
                        self.warnings.append({
                            'type': 'new_window_warning',
                            'message': f"Link #{i} opens in new window without indication",
                            'location': location,
                            'element': f"<a href=\"{href[:30]}...\" target=\"_blank\">{link_text}</a>",
                            'fix': "Add '(opens in new window)' to link text or use aria-label to indicate behavior"
                        })
        
        if issues_found == 0 and len(links) > 0:
            self.passed_checks.append(f"All {len(links)} links have accessible text")
    
    def check_title(self, soup):
        """Enhanced title checking"""
        title = soup.find("title")
        if not title:
            self.issues.append({
                'type': 'missing_title',
                'message': "Missing <title> tag",
                'location': "<head> section",
                'element': "<head>",
                'fix': "Add <title>Page Title</title> inside the <head> element"
            })
        elif not title.text.strip():
            self.issues.append({
                'type': 'empty_title',
                'message': "Empty <title> tag",
                'location': "<head> section",
                'element': "<title></title>",
                'fix': "Add descriptive text between <title> and </title> tags"
            })
        elif len(title.text.strip()) < 10:
            self.warnings.append({
                'type': 'short_title',
                'message': f"Title is very short: '{title.text.strip()}'",
                'location': "<head> section",
                'element': f"<title>{title.text.strip()}</title>",
                'fix': "Expand title to be more descriptive (10-60 characters recommended)"
            })
        elif len(title.text.strip()) > 60:
            self.warnings.append({
                'type': 'long_title',
                'message': f"Title is very long ({len(title.text.strip())} characters)",
                'location': "<head> section",
                'element': f"<title>{title.text.strip()[:50]}...</title>",
                'fix': "Shorten title to under 60 characters for better search result display"
            })
        else:
            self.passed_checks.append("Page has appropriate title")
    
    def check_lang_attribute(self, soup):
        """Check for language attribute"""
        html_tag = soup.find('html')
        if not html_tag or not html_tag.get('lang'):
            self.issues.append({
                'type': 'missing_lang',
                'message': "Missing 'lang' attribute on <html> element",
                'location': "Document root",
                'element': "<html>",
                'fix': "Add lang=\"en\" (or appropriate language code) to <html> tag: <html lang=\"en\">"
            })
        else:
            self.passed_checks.append("Page language is properly declared")
    
    def _get_element_location(self, element):
        """Get a human-readable location description for an element"""
        location_parts = []
        
        # Check if it's in a specific section
        section = element.find_parent(['header', 'nav', 'main', 'footer', 'section', 'article', 'aside'])
        if section:
            location_parts.append(f"in <{section.name}>")
        
        # Check for nearby headings
        heading = element.find_previous(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
        if heading:
            heading_text = heading.get_text().strip()[:30]
            location_parts.append(f"near '{heading_text}' heading")
        
        # Check for form context
        form = element.find_parent('form')
        if form:
            location_parts.append("in form")
        
        # Get position relative to siblings
        parent = element.parent
        if parent:
            siblings = parent.find_all(element.name, recursive=False)
            if len(siblings) > 1:
                position = siblings.index(element) + 1
                location_parts.append(f"element #{position}")
        
        return ' | '.join(location_parts) if location_parts else "unknown location"
    
    def check_skip_links(self, soup):
        """Check for skip navigation links"""
        # Look for skip links (usually the first link on the page)
        first_link = soup.find('a', href=True)
        if first_link:
            link_text = first_link.get_text(strip=True).lower()
            href = first_link.get('href', '')
            
            if 'skip' in link_text and href.startswith('#'):
                self.passed_checks.append("Skip navigation link found")
            else:
                self.warnings.append({
                    'type': 'no_skip_link',
                    'message': "No skip navigation link detected",
                    'location': "Beginning of page",
                    'element': "First link on page",
                    'fix': "Add a 'Skip to main content' link as the first focusable element: <a href=\"#main\">Skip to main content</a>"
                })
        else:
            self.warnings.append({
                'type': 'no_links',
                'message': "No links found to check for skip navigation",
                'location': "Document",
                'element': "<body>",
                'fix': "Add navigation links and include a 'Skip to main content' link for keyboard users"
            })
    
    def check_tables(self, soup):
        """Check table accessibility"""
        tables = soup.find_all('table')
        
        for i, table in enumerate(tables, 1):
            location = self._get_element_location(table)
            
            # Check for table headers
            headers = table.find_all('th')
            if not headers:
                self.warnings.append({
                    'type': 'table_no_headers',
                    'message': f"Table #{i} without header cells found",
                    'location': location,
                    'element': "<table>",
                    'fix': "Add <th> elements for column/row headers or use <th scope=\"col\"> for column headers"
                })
            
            # Check for caption
            caption = table.find('caption')
            if not caption:
                self.warnings.append({
                    'type': 'table_no_caption',
                    'message': f"Table #{i} without caption found",
                    'location': location,
                    'element': "<table>",
                    'fix': "Add <caption>Table description</caption> as the first child of <table> to describe table purpose"
                })
    
    def check_form_structure(self, soup):
        """Check form structure and fieldsets"""
        forms = soup.find_all('form')
        
        for i, form in enumerate(forms, 1):
            location = self._get_element_location(form)
            
            # Check for fieldsets in complex forms
            inputs = form.find_all(['input', 'select', 'textarea'])
            fieldsets = form.find_all('fieldset')
            
            if len(inputs) > 5 and len(fieldsets) == 0:
                self.warnings.append({
                    'type': 'complex_form_no_fieldsets',
                    'message': f"Form #{i} is complex ({len(inputs)} inputs) but has no fieldsets for grouping",
                    'location': location,
                    'element': f"<form> with {len(inputs)} inputs",
                    'fix': "Group related form controls using <fieldset><legend>Group name</legend>...</fieldset>"
                })
            
            # Check fieldsets have legends
            for j, fieldset in enumerate(fieldsets, 1):
                fieldset_location = self._get_element_location(fieldset)
                legend = fieldset.find('legend')
                if not legend:
                    self.issues.append({
                        'type': 'fieldset_no_legend',
                        'message': f"Fieldset #{j} in form #{i} has no legend",
                        'location': fieldset_location,
                        'element': "<fieldset>",
                        'fix': "Add <legend>Descriptive group name</legend> as the first child of <fieldset>"
                    })
    
    def run_checks(self):
        """Run all accessibility checks"""
        html = self.fetch_page()
        soup = BeautifulSoup(html, 'html.parser')
        
        # Run all checks
        self.check_title(soup)
        self.check_lang_attribute(soup)
        self.check_alt_texts(soup)
        self.check_form_labels(soup)
        self.check_headings(soup)
        self.check_links(soup)
        self.check_skip_links(soup)
        self.check_tables(soup)
        self.check_form_structure(soup)
    
    def get_summary(self):
        """Get a summary of the accessibility analysis"""
        # Convert old string format to new dict format for backward compatibility
        formatted_issues = []
        for issue in self.issues:
            if isinstance(issue, str):
                formatted_issues.append({
                    'type': 'legacy',
                    'message': issue,
                    'location': 'unknown',
                    'element': 'unknown',
                    'fix': 'Review and fix manually'
                })
            else:
                formatted_issues.append(issue)
        
        formatted_warnings = []
        for warning in self.warnings:
            if isinstance(warning, str):
                formatted_warnings.append({
                    'type': 'legacy',
                    'message': warning,
                    'location': 'unknown',
                    'element': 'unknown',
                    'fix': 'Review and improve manually'
                })
            else:
                formatted_warnings.append(warning)
        
        return {
            'total_issues': len(formatted_issues),
            'total_warnings': len(formatted_warnings),
            'total_passed': len(self.passed_checks),
            'issues': formatted_issues,
            'warnings': formatted_warnings,
            'passed_checks': self.passed_checks
        }
    
    def get_assessment(self):
        """Get overall accessibility assessment"""
        total_issues = len(self.issues)
        total_warnings = len(self.warnings)
        
        if total_issues == 0:
            if total_warnings == 0:
                return "EXCELLENT", "No accessibility issues detected!", "success"
            else:
                return "GOOD", "No critical issues, but some improvements possible.", "warning"
        elif total_issues <= 3:
            return "FAIR", "Some accessibility issues need attention.", "warning"
        else:
            return "POOR", "Multiple accessibility issues require immediate attention.", "error"
