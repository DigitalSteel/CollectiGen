# External legal review request

Prepared for roadmap item `REL-03` from implementation checkpoint `fc7508b` on
2026-07-20. This is a factual review packet, not legal advice or a legal opinion.
It deliberately separates verified product behavior from the decisions requested
from qualified counsel.

## Information the project owner must supply privately

- Legal name of the individual or entity that will publish CollectiGen.
- Domicile and intended launch jurisdictions.
- Whether the first public release will be source/Community-only or accompanied by
  the separately planned Official distribution described under `BUS-01`. No funding
  link, storefront, payment account, price, or paid edition is currently approved or
  implemented.
- Intended domain names and account handles, and whether any are already owned.
- Whether counsel should assess use alone, federal registration, or both.

Do not add private identity, address, account, payment, or attorney-client material
to this repository. Supply it to counsel outside the checkout.

## Product summary

CollectiGen is a Windows, offline-first desktop application for organizing image
libraries, preserving image and generation metadata, managing local knowledge,
preparing datasets, and optionally running local AI tag and description models.
The planned public application code license is AGPL-3.0-or-later. Original public
documentation and the copyrightable selection, organization, and additions in
compiled knowledge use CC-BY-SA-4.0. Third-party and user-owned material remains
under its own terms.

No public repository, package, public release, funding account, or paid edition has
been published. The private maintainer repository remains named `TagManager`; that
compatibility name is not presented as the proposed public mark. The working public
identity is **CollectiGen**, with the tagline
**“Collect. Identify. Organize. Generate.”**

The approved planning direction keeps the AGPL source and a useful offline Community
edition on GitHub. A later Official distribution would be sold through an external
merchant-of-record checkout for a maintainer-built package, a stated update period,
and defined support. The application would contain no embedded checkout, mandatory
account, activation, automatic entitlement contact, telemetry, or expiry behavior.
Steam is only a possible later DRM-free secondary storefront and is not approved for
implementation or publication.

## Question 1: CollectiGen identity

### Verified facts

- The application currently uses CollectiGen as an unpublished working identity.
- The private maintainer repository and checkout remain named `TagManager`; no public
  repository or remote rename has been created.
- Earlier automated searches found no indexed exact-name software/company,
  federal-mark result, PyPI project, npm package, or GitHub account. Those searches
  were preliminary and did not cover common-law rights comprehensively.
- A fresh 2026-07-20 endpoint check found no record for `collectigen.org`,
  `collectigen.dev`, the PyPI project name `collectigen`, the npm package name
  `collectigen`, or the GitHub account `collectigen`. Absence at an endpoint is not
  a reservation or ownership right and may change at any time.
- Contrary to the earlier domain screen, Verisign's official RDAP service reports
  that `COLLECTIGEN.COM` was registered on 2025-10-05 and is currently subject to
  transfer prohibition, with an expiration date of 2026-10-05. The domain resolved
  to `192.64.119.46`; an HTTPS request timed out and no indexed site was found. The
  project does not own or control this domain.
- A `collectigen.app` checkout attempt on 2026-07-20 did not complete because the
  registrar reported that it could not verify trademark claims. No purchase or
  ownership is recorded; availability and registrar policy must be rechecked at the
  time of any later registration attempt.
- The USPTO explains that federal database searching is only one part of clearance;
  potentially conflicting unregistered/common-law marks may matter, and similarity
  depends on wording, sound, meaning, commercial impression, and related goods or
  services. See <https://www.uspto.gov/trademarks/search/federal-trademark-searching>.

### Preliminary goods/services description for counsel to refine

Downloadable desktop software for organizing and searching digital image
collections; preserving and editing image metadata; managing local image-related
knowledge; preparing image datasets; and running optional local machine-learning
analysis for image tags and written descriptions. Planned later adapters may support
local image generation, training handoff, and model/resource management, but those
features should not be represented as shipped until implemented.

### Requested legal answers

1. Is **CollectiGen** reasonably available for the described software and planned
   services in the owner's intended jurisdictions, considering exact, phonetic,
   semantic, design, state, business-name, domain, application-store, and common-law
   conflicts rather than exact federal matches alone?
2. Does the tagline create a separate clearance or registration concern?
3. Does the occupied `collectigen.com` domain materially change the recommendation,
   and what domain presentation would avoid implying affiliation with its registrant?
4. Which owner name, filing basis, jurisdictions, and goods/services classes should
   be used if registration is recommended?
5. Should publication wait for filing, registration, acquisition of particular
   domains/handles, or another concrete milestone?

## Question 2: optional JoyCaption/Llama treatment

### Verified product behavior

- CollectiGen does not bundle JoyCaption model weights in its source export or
  portable package.
- Only after an explicit user confirmation, Setup offers to download
  `fancyfeast/llama-joycaption-beta-one-hf-llava` at exact revision
  `ebf414ea497a020da0f82df3913e5b6cb8e9663a` from Hugging Face.
- The model source code is attributed to the Apache-2.0 JoyCaption repository. The
  selected model weights are separately identified as Llama 3.1 material and are
  never called OSI open source.
- Before acquisition, Setup identifies the Llama 3.1 Community License, Acceptable
  Use Policy, separate terms, and **Built with Llama** attribution. The repository
  and package retain the full Llama 3.1 license, and the installed model directory
  receives an exact revision/source/license marker and notices.
- Inference runs locally. Images, prompts, metadata, Image Knowledge, and generated
  descriptions are not sent to Meta or Hugging Face during inference. The generated
  description remains reviewable evidence and is not silently confirmed as a fact.
- The public application would facilitate end-user acquisition and use but would not
  itself convey the weights. A public-build exclusion can remove or disable this
  acquisition path without weakening ordinary use or the WD tagger capability.

### Relevant upstream terms

The official Llama 3.1 license states that specified redistribution/product uses
require a copy of the agreement and prominent **Built with Llama** presentation,
requires the attribution notice with distributed copies of Llama materials,
incorporates the Acceptable Use Policy, and places responsibility for determining
the appropriateness of use or redistribution on the licensee. See
<https://github.com/meta-llama/llama-models/blob/main/models/llama3_1/LICENSE>.

### Requested legal answers

1. Does distributing CollectiGen with this optional direct-acquisition workflow make
   the publisher's product a product that contains or makes available Llama materials,
   even though the weights are obtained directly by the end user after installation?
2. Do the packaged license, pre-acquisition disclosure, installed notice, exact
   revision marker, and prominent **Built with Llama** About/documentation treatment
   satisfy every applicable condition for this workflow?
3. Must the Acceptable Use Policy be reproduced in full, or is the current disclosure,
   incorporated-license copy, and durable official link sufficient?
4. Does the product need additional user assent, downstream-use restrictions,
   trademark wording, privacy disclosure, or removal/termination behavior?
5. If the current treatment is insufficient or uncertain, does excluding public
   JoyCaption acquisition fully remove this release blocker, assuming no weights or
   Llama runtime materials are conveyed?

## Microsoft runtime prerequisite disposition

The audited official Python and PySide6 wheels contain unmodified Microsoft Visual
C++ runtime DLLs. Microsoft states that redistribution of the package, merge modules,
or individual binaries is limited to appropriately licensed Visual Studio users and
subject to the applicable Microsoft Software License Terms. See
<https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170>.

The project is changing the public portable-package design so it does not convey
those DLL copies. Instead, it requires a sufficiently recent official system-wide
x64 Visual C++ runtime, verifies the prerequisite before Python starts, offers only
an explicit link to Microsoft's official download page, and can validate and run an
end-user-supplied Microsoft-signed offline installer. This technical disposition
does not claim redistribution rights and does not place Microsoft's installer in the
repository or package.

Counsel may confirm that this no-copy prerequisite design removes the downstream DLL
redistribution question. If counsel instead recommends bundling Microsoft's installer
or individual DLLs, do not change the design until the publisher's applicable license
and exact redistribution conditions have been documented.

## Question 3: commercial open-source distribution

### Planned boundary for review

- GitHub provides the AGPL Corresponding Source and Community route.
- A project website links to a merchant-of-record checkout; the desktop application
  processes no payment details and contacts no storefront or entitlement service
  automatically.
- An Official purchase covers verified distribution, a stated update period, and
  defined support. The downloaded version remains usable after that period.
- Checkout, support, refund, and trademark terms must not restrict AGPL rights or
  misrepresent third-party components, optional models, public facts, or user data.
- A Studio offer will not claim unimplemented team behavior. Steam, if later pursued,
  will require its own agreement and license review and is intended to be DRM-free
  without Steamworks API integration.

### Requested legal answers

1. What exact seller identity, terms of sale, refund/cancellation terms, consumer
   notices, tax/VAT handling, privacy disclosures, and merchant-of-record allocation
   are required in the intended launch jurisdictions?
2. Does selling an Official AGPL build with update and support benefits require any
   additional source offer, notice, checkout wording, or separation between software
   license and service terms, and which restrictions must be avoided?
3. What wording may distinguish an official CollectiGen build and support entitlement
   without overstating trademark rights or limiting lawful redistribution?
4. Are the permanent-use and end-of-update/support promises sufficiently clear, and
   what warranty, liability, response-time, version-support, or refund qualifications
   should accompany them?
5. Before any Steam submission, what additional review is required for the Steam
   Distribution Agreement, AGPL application delivery without linked Steamworks code
   or DRM, corresponding-source access, offline execution, refunds, and parity with
   direct purchasers?

## Requested response format

For each question, please return **approved**, **approved with exact required
changes**, or **not approved**, identify the jurisdiction and assumptions, and cite
the controlling terms or search evidence. The project will retain only the final
nonprivileged disposition and required implementation changes in its public release
record; attorney-client communications and private owner information remain outside
the repository.
