#
# Copyright (c) 2026 Wind River Systems, Inc.
#
# SPDX-License-Identifier: Apache-2.0
#

import mock
import os
import unittest
import yaml

from k8sapp_cert_manager.common import constants as app_constants
from k8sapp_cert_manager.helm import trust_manager
from k8sapp_cert_manager.tests import test_plugins

from sysinv.common import constants
from sysinv.common import exception
from sysinv.helm import common

from sysinv.tests.db import base as dbbase
from sysinv.tests.db import utils as dbutils
from sysinv.tests.helm import base


class TrustManagerTestCase(test_plugins.K8SAppCertMgrAppMixin,
                           base.HelmTestCaseMixin):

    def setUp(self):
        super(TrustManagerTestCase, self).setUp()
        self.app = dbutils.create_test_app(name='cert-manager')


class TrustManagerIPv4ControllerHostTestCase(TrustManagerTestCase,
                                             dbbase.ProvisionedControllerHostTestCase):

    def test_replicas(self):
        overrides = self.operator.get_helm_chart_overrides(
            app_constants.HELM_CHART_TRUST_MANAGER,
            cnamespace=common.HELM_NS_CERT_MANAGER)

        self.assertOverridesParameters(overrides, {
            # 1 replica for 1 controller
            'replicaCount': 1
        })


class TrustManagerIPv6AIODuplexSystemTestCase(TrustManagerTestCase,
                                              dbbase.BaseIPv6Mixin,
                                              dbbase.ProvisionedAIODuplexSystemTestCase):

    def test_replicas(self):
        overrides = self.operator.get_helm_chart_overrides(
            app_constants.HELM_CHART_TRUST_MANAGER,
            cnamespace=common.HELM_NS_CERT_MANAGER)

        self.assertOverridesParameters(overrides, {
            # 2 replicas for 2 controllers
            'replicaCount': 2
        })


class TestTrustManagerHelmUnit(unittest.TestCase):
    """Unit tests for TrustManagerHelm without the sysinv database."""

    def setUp(self):
        self.patcher_base = mock.patch(
            'sysinv.helm.base.BaseHelm.__init__', return_value=None)
        self.patcher_base.start()
        self.helm = trust_manager.TrustManagerHelm(mock.MagicMock())
        self.helm._num_replicas_for_platform_app = mock.MagicMock(
            return_value=2)

    def tearDown(self):
        self.patcher_base.stop()

    def test_chart(self):
        self.assertEqual(self.helm.CHART, 'trust-manager')

    def test_supported_namespaces(self):
        self.assertIn(common.HELM_NS_CERT_MANAGER,
                      self.helm.SUPPORTED_NAMESPACES)

    def test_supported_app_namespaces(self):
        self.assertIn(
            common.HELM_NS_CERT_MANAGER,
            self.helm.SUPPORTED_APP_NAMESPACES[
                constants.HELM_APP_CERT_MANAGER])

    def test_get_namespaces(self):
        self.assertEqual(self.helm.get_namespaces(),
                         self.helm.SUPPORTED_NAMESPACES)

    def test_get_overrides_namespace(self):
        result = self.helm.get_overrides(namespace=common.HELM_NS_CERT_MANAGER)
        self.assertEqual(result, {'replicaCount': 2})

    def test_get_overrides_all_namespaces(self):
        result = self.helm.get_overrides(namespace=None)
        self.assertEqual(result,
                         {common.HELM_NS_CERT_MANAGER: {'replicaCount': 2}})

    def test_get_overrides_invalid_namespace(self):
        self.assertRaises(exception.InvalidHelmNamespace,
                          self.helm.get_overrides,
                          namespace='invalid-ns')


class TestTrustManagerManifests(unittest.TestCase):
    """The chart name must match the FluxCD manifests.

    sysinv finds the HelmRelease and its override Secrets by chart name.
    """

    MANIFEST_DIR = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        '..', '..', '..', '..', 'stx-cert-manager-helm',
        'stx-cert-manager-helm', 'fluxcd-manifests',
        app_constants.HELM_CHART_TRUST_MANAGER)

    def setUp(self):
        if not os.path.isdir(self.MANIFEST_DIR):
            self.skipTest('FluxCD manifests not available')

    def _load(self, name):
        with open(os.path.join(self.MANIFEST_DIR, name)) as f:
            return yaml.safe_load(f)

    def test_helmrelease_name(self):
        helmrelease = self._load('helmrelease.yaml')
        self.assertEqual(helmrelease['metadata']['name'],
                         app_constants.HELM_CHART_TRUST_MANAGER)
        self.assertEqual(helmrelease['spec']['chart']['spec']['chart'],
                         app_constants.HELM_CHART_TRUST_MANAGER)

    def test_override_files(self):
        for kind in ('static', 'system'):
            name = '%s-%s-overrides.yaml' % (
                app_constants.HELM_CHART_TRUST_MANAGER, kind)
            self.assertTrue(
                os.path.isfile(os.path.join(self.MANIFEST_DIR, name)), name)
