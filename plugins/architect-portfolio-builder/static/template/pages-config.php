<?php
// Master config for the access-control layer.
//
// Source of truth for which pages are gated. The admin dashboard reads
// and rewrites this file when Dave toggles a page's state.
//
// On-disk reality differs slightly from the spec: 18 detail pages cover
// 19 project cards (project-title-14-b serves three cards on the grid).
// Total gateable pages = 18 projects + about + skills = 20.
//
// Each entry:
//   type   'project' | 'page'
//   slug   filename without extension; for projects, becomes projects/<slug>.php
//   title  human label shown in the admin dashboard
//   gated  true = gated, false = fully public

return [
  // Projects (23 detail pages, 24 cards)
  ['type' => 'project', 'slug' => 'project-title-11',                'title' => '[PROJECT_TITLE_11] / [PROJECT_TITLE_10]',                    'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-13',      'title' => '[PROJECT_TITLE_13]',                           'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-14-a',        'title' => '[PROJECT_TITLE_14] — Amenity',                             'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-14-b',        'title' => '1221, 1222 & 1224 Walnut',                          'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-02-b',                'title' => '[PROJECT_TITLE_02_B] Street',                                'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-02',                'title' => '[PROJECT_TITLE_02]',                                'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-12',             'title' => '[PROJECT_TITLE_12]',                             'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-03-a',  'title' => '[PROJECT_TITLE_03_A]',                         'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-03-b',  'title' => '[PROJECT_TITLE_03]',                                   'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-04',                    'title' => '[PROJECT_TITLE_04]',                                           'gated' => true],
  ['type' => 'project', 'slug' => '5th-walnut-garage',          'title' => '[PROJECT_TITLE_16] Parking Garage',                       'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-05',               'title' => '[PROJECT_TITLE_05]',                                  'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-26',                    'title' => '[PROJECT_TITLE_26]',                                           'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-15',              'title' => '[PROJECT_TITLE_15]',                                     'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-18',          'title' => '[PROJECT_TITLE_18] Lee’s Summit',                                'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-25',         'title' => '[PROJECT_TITLE_25]',                                'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-17',               'title' => '[PROJECT_TITLE_17]',                         'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-22',     'title' => '[PROJECT_TITLE_22]',     'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-09',              'title' => '[PROJECT_TITLE_09]',                       'gated' => true],
  ['type' => 'project', 'slug' => 'old-hawthorne-residences',   'title' => '[PROJECT_TITLE_21]',                   'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-06-b',               'title' => '[PROJECT_TITLE_06] Building B',   'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-08',              'title' => '[PROJECT_TITLE_08]',                          'gated' => true],
  ['type' => 'project', 'slug' => 'project-title-20',       'title' => '[PROJECT_TITLE_20]',                       'gated' => true],

  // Standalone pages
  ['type' => 'page',    'slug' => 'about',                      'title' => 'About',                                             'gated' => true],
  ['type' => 'page',    'slug' => 'skills',                     'title' => 'Skills',                                            'gated' => true],
];
